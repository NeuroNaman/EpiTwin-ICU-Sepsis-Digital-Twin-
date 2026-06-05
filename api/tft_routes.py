"""
api/tft_routes.py
==================
REST endpoints for the Temporal Fusion Transformer Digital Twin.

Endpoints:
    GET  /tft/status                       — model readiness + comparison with LSTM
    POST /tft/patient/{id}/simulate        — TFT simulation with uncertainty
    POST /tft/patient/{id}/attention       — interpretable attention + VSN maps
    POST /tft/patient/{id}/compare-models  — LSTM vs TFT side-by-side comparison
    POST /tft/simulate-treatment           — ad-hoc TFT simulation (raw vitals)
"""

from __future__ import annotations

import logging
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field

from middleware.auth import verify_token

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/tft", tags=["🧠 TFT — Interpretable AI"])

BASE_DIR      = Path(__file__).resolve().parent.parent
TFT_MODEL_PATH = BASE_DIR / "models" / "tft_model.keras"
LST_MODEL_PATH = BASE_DIR / "models" / "lstm_model.keras"


# ---------------------------------------------------------------------------
# Schemas
# ---------------------------------------------------------------------------

class TFTSimRequest(BaseModel):
    treatment:    str = Field("antibiotics", description="Treatment key")
    future_steps: int = Field(6, ge=1, le=12)


class TFTAttentionRequest(BaseModel):
    treatment: str = Field("no_intervention")
    n_samples: int = Field(5, ge=1, le=20, description="MC samples for attention averaging")


class AdHocTFTRequest(BaseModel):
    vitals: list[dict] = Field(..., description="List of vital dicts (blood_pressure,glucose,heart_rate,inflammation)")
    age:           float = Field(..., ge=0, le=120)
    genetic_risk:  float = Field(..., ge=0.0, le=1.0)
    treatment:     str   = Field("antibiotics")
    future_steps:  int   = Field(6, ge=1, le=12)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _load_patient(patient_id: int):
    from db.database import SessionLocal, PatientProfile, VitalHistory
    db = SessionLocal()
    try:
        profile = db.query(PatientProfile).filter(
            PatientProfile.patient_id == patient_id
        ).first()
        if not profile:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Patient {patient_id} not found.",
            )
        rows = (
            db.query(VitalHistory)
            .filter(VitalHistory.patient_id == patient_id)
            .order_by(VitalHistory.timestep)
            .all()
        )
        vitals = [
            {
                "blood_pressure": v.blood_pressure,
                "glucose":        v.glucose,
                "heart_rate":     v.heart_rate,
                "inflammation":   v.inflammation,
            }
            for v in rows
        ]
        return profile, vitals
    finally:
        db.close()


def _tft_available() -> bool:
    return TFT_MODEL_PATH.exists()


def _lstm_available() -> bool:
    return LST_MODEL_PATH.exists()


# ---------------------------------------------------------------------------
# Endpoints
# ---------------------------------------------------------------------------

@router.get("/status", summary="TFT model status and comparison with LSTM")
def tft_status(username: str = Depends(verify_token)):
    tft_ok  = _tft_available()
    lstm_ok = _lstm_available()

    return {
        "tft_available":   tft_ok,
        "lstm_available":  lstm_ok,
        "tft_model_path":  str(TFT_MODEL_PATH),
        "lstm_model_path": str(LST_MODEL_PATH),
        "tft_advantages": [
            "Interpretable attention maps — see which timesteps drove predictions",
            "Variable Selection Networks — which vitals matter most per timestep",
            "Static covariate integration — patient demographics guide temporal processing",
            "Generally higher AUC on medical time-series benchmarks",
        ],
        "recommendation": (
            "TFT model trained and ready — use /tft/patient/{id}/simulate for interpretable predictions."
            if tft_ok else
            "TFT not yet trained. Run: python -m ml.train_tft"
        ),
        "training_command": "python -m ml.train_tft",
    }


@router.post("/patient/{patient_id}/simulate",
             summary="TFT simulation with uncertainty quantification")
def tft_simulate(
    patient_id: int,
    body:       TFTSimRequest,
    username:   str = Depends(verify_token),
):
    if not _tft_available():
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="TFT model not trained. Run: python -m ml.train_tft",
        )

    profile, vitals = _load_patient(patient_id)

    if len(vitals) < 3:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"Patient {patient_id} has insufficient vital history ({len(vitals)} readings, need ≥ 3).",
        )

    # Try TFT first, fall back to LSTM/heuristic on model load error
    model_used = "TFT_v1"
    try:
        from ml.tft_simulator import simulate_tft
        result = simulate_tft(
            vitals, float(profile.age), float(profile.genetic_risk),
            body.treatment, body.future_steps,
        )
    except Exception as tft_err:
        logger.warning("TFT load error (%s), falling back to LSTM/heuristic.", tft_err)
        try:
            from ml.simulator import simulate_treatment
            result = simulate_treatment(
                vitals, float(profile.age), float(profile.genetic_risk),
                body.treatment, body.future_steps,
            )
            model_used = result.get("inference_mode", "LSTM_v2")
        except Exception as e:
            logger.exception("All simulators failed: %s", e)
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"TFT simulation failed: {e}",
            )

    return {
        "patient_id":   patient_id,
        "patient_name": profile.name,
        "model_used":   model_used,
        **result,
    }


@router.post("/patient/{patient_id}/attention",
             summary="Extract interpretable attention + VSN weights from TFT")
def tft_attention(
    patient_id: int,
    body:       TFTAttentionRequest,
    username:   str = Depends(verify_token),
):
    if not _tft_available():
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="TFT model not trained. Run: python -m ml.train_tft",
        )

    profile, vitals = _load_patient(patient_id)

    if len(vitals) < 3:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"Insufficient vital history for attention extraction.",
        )

    try:
        from ml.tft_simulator import get_tft_attention
        attn = get_tft_attention(
            vitals, float(profile.age), float(profile.genetic_risk),
            body.treatment, body.n_samples,
        )
    except Exception as e:
        logger.exception("TFT attention error: %s", e)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Attention extraction failed: {e}",
        )

    return {
        "patient_id":   patient_id,
        "patient_name": profile.name,
        "sofa_proxy":   float(profile.genetic_risk),
        **attn,
        "how_to_read": {
            "attention_maps": (
                "Shape (n_heads, T, T). attn[h][t][s] = how much timestep t "
                "attended to past step s. High values = strong temporal dependency."
            ),
            "vsn_weights": (
                "Shape (T, num_vitals). vsn[t][v] = importance of vital v at timestep t. "
                "Vitals: [blood_pressure, glucose, heart_rate, inflammation]."
            ),
        },
    }


@router.post("/patient/{patient_id}/compare-models",
             summary="Side-by-side LSTM vs TFT prediction comparison")
def compare_models(
    patient_id: int,
    body:       TFTSimRequest,
    username:   str = Depends(verify_token),
):
    profile, vitals = _load_patient(patient_id)

    if len(vitals) < 3:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Insufficient vital history for model comparison.",
        )

    results = {
        "patient_id":   patient_id,
        "patient_name": profile.name,
        "treatment":    body.treatment,
        "lstm":         None,
        "tft":          None,
    }

    # LSTM
    if _lstm_available():
        try:
            from ml.simulator import simulate_treatment
            results["lstm"] = simulate_treatment(
                vitals, float(profile.age), float(profile.genetic_risk),
                body.treatment, body.future_steps,
            )
            results["lstm"]["model"] = "LSTM_v2"
        except Exception as e:
            results["lstm"] = {"error": str(e)}
    else:
        results["lstm"] = {"status": "not_trained"}

    # TFT
    if _tft_available():
        try:
            from ml.tft_simulator import simulate_tft
            results["tft"] = simulate_tft(
                vitals, float(profile.age), float(profile.genetic_risk),
                body.treatment, body.future_steps,
            )
        except Exception as e:
            results["tft"] = {"error": str(e)}
    else:
        results["tft"] = {"status": "not_trained", "train_cmd": "python -m ml.train_tft"}

    # Agreement metric
    if (isinstance(results["lstm"], dict) and "final_risk_score" in results["lstm"] and
            isinstance(results["tft"], dict) and "final_risk_score" in results["tft"]):
        lstm_risk = results["lstm"]["final_risk_score"]
        tft_risk  = results["tft"]["final_risk_score"]
        diff      = abs(lstm_risk - tft_risk)
        results["model_agreement"] = {
            "risk_delta":   round(diff, 4),
            "agreement":    "High" if diff < 0.05 else "Moderate" if diff < 0.15 else "Low",
            "recommendation": (
                "Both models agree — high confidence in prediction." if diff < 0.05 else
                "Models diverge — consider TFT attention maps for deeper insight." if diff < 0.15 else
                "Significant disagreement — use clinical judgment and inspect TFT attention."
            ),
        }

    return results


@router.post("/simulate-treatment",
             summary="Ad-hoc TFT simulation with raw vitals (no DB lookup)")
def adhoc_tft_simulate(
    body:     AdHocTFTRequest,
    username: str = Depends(verify_token),
):
    if not _tft_available():
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="TFT model not trained. Run: python -m ml.train_tft",
        )
    try:
        from ml.tft_simulator import simulate_tft
        return simulate_tft(
            body.vitals, body.age, body.genetic_risk,
            body.treatment, body.future_steps,
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(e),
        )
