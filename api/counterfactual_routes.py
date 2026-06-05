"""
api/counterfactual_routes.py
=============================
REST endpoints for counterfactual reasoning — "What if we'd acted earlier?"

Endpoints:
    POST /counterfactual/patient/{id}         — single scenario
    POST /counterfactual/patient/{id}/bulk    — all treatments × all timesteps
    POST /counterfactual/ad-hoc              — raw vitals (no DB)
"""

from __future__ import annotations

import logging
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field

from middleware.auth import verify_token

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/counterfactual", tags=["🔮 Counterfactual Reasoning"])

BASE_DIR        = Path(__file__).resolve().parent.parent
LSTM_MODEL_PATH = BASE_DIR / "models" / "lstm_model.keras"
TFT_MODEL_PATH  = BASE_DIR / "models" / "tft_model.keras"


# ---------------------------------------------------------------------------
# Schemas
# ---------------------------------------------------------------------------

class CounterfactualRequest(BaseModel):
    treatment:        str = Field("antibiotics", description="Treatment to apply at branch point")
    intervention_at:  int = Field(6, ge=0, description="Timestep index where treatment is applied")
    future_steps:     int = Field(6, ge=1, le=12)
    prefer_tft:       bool = Field(True, description="Use TFT if available")


class AdHocCFRequest(BaseModel):
    vitals:           list[dict] = Field(...)
    age:              float = Field(..., ge=0, le=120)
    genetic_risk:     float = Field(..., ge=0.0, le=1.0)
    treatment:        str   = Field("antibiotics")
    intervention_at:  int   = Field(6, ge=0)
    future_steps:     int   = Field(6, ge=1, le=12)
    prefer_tft:       bool  = Field(True)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _require_model():
    if not LSTM_MODEL_PATH.exists() and not TFT_MODEL_PATH.exists():
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=(
                "No trained model found. Run one of:\n"
                "  python -m ml.train\n"
                "  python -m ml.train_tft"
            ),
        )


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


# ---------------------------------------------------------------------------
# Endpoints
# ---------------------------------------------------------------------------

@router.post(
    "/patient/{patient_id}",
    summary="Counterfactual: what if treatment had started at timestep T?",
)
def counterfactual_patient(
    patient_id: int,
    body:       CounterfactualRequest,
    username:   str = Depends(verify_token),
):
    """
    Computes two parallel 6-step trajectories:
    - **Actual**:         no-intervention projection from timestep T
    - **Counterfactual**: chosen treatment applied from timestep T

    The risk_reduction and NNT quantify the clinical benefit of earlier action.
    """
    _require_model()
    profile, vitals = _load_patient(patient_id)

    if len(vitals) < 3:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"Patient {patient_id} has insufficient vital history ({len(vitals)} readings).",
        )

    if body.intervention_at >= len(vitals):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"intervention_at={body.intervention_at} is out of range "
                   f"(patient has {len(vitals)} readings, max index={len(vitals)-1}).",
        )

    try:
        from core.counterfactual import compute_counterfactual
        result = compute_counterfactual(
            vitals,
            age=float(profile.age),
            genetic_risk=float(profile.genetic_risk),
            treatment=body.treatment,
            intervention_at=body.intervention_at,
            future_steps=body.future_steps,
            prefer_tft=body.prefer_tft,
        )
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(e))
    except Exception as e:
        logger.exception("Counterfactual error patient=%d: %s", patient_id, e)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Counterfactual computation failed: {e}",
        )

    return {
        "patient_id":   patient_id,
        "patient_name": profile.name,
        "condition":    profile.med_condition,
        **result,
    }


@router.post(
    "/patient/{patient_id}/bulk",
    summary="Bulk counterfactual: all treatments × all timesteps ranked",
)
def bulk_counterfactual_patient(
    patient_id: int,
    future_steps: int = 6,
    prefer_tft:   bool = True,
    username: str = Depends(verify_token),
):
    """
    Runs counterfactual analysis for every treatment at every timestep
    and returns results ranked by risk_reduction (highest first).

    Use this to find the single "best what-if" scenario — which treatment
    at which timestep would have helped the most.
    """
    _require_model()
    profile, vitals = _load_patient(patient_id)

    if len(vitals) < 3:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Insufficient vital history.",
        )

    try:
        from core.counterfactual import bulk_counterfactual
        ranked = bulk_counterfactual(
            vitals, float(profile.age), float(profile.genetic_risk),
            future_steps, prefer_tft,
        )
    except Exception as e:
        logger.exception("Bulk counterfactual error: %s", e)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(e),
        )

    return {
        "patient_id":     patient_id,
        "patient_name":   profile.name,
        "total_scenarios": len(ranked),
        "best_scenario":   ranked[0] if ranked else None,
        "ranked_scenarios": ranked[:20],  # top 20
    }


@router.post("/ad-hoc", summary="Counterfactual for custom vitals (no patient DB lookup)")
def adhoc_counterfactual(
    body:     AdHocCFRequest,
    username: str = Depends(verify_token),
):
    _require_model()
    try:
        from core.counterfactual import compute_counterfactual
        return compute_counterfactual(
            body.vitals, body.age, body.genetic_risk,
            body.treatment, body.intervention_at,
            body.future_steps, body.prefer_tft,
        )
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(e))
