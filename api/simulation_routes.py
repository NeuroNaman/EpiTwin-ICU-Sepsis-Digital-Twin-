"""
api/simulation_routes.py
=========================
Simulation & Patient Profile routes.

Prefix: /patient
Auth:   Required (inherited from app-level dependency)

Endpoints:
    GET  /patient/treatments             — list all treatments with descriptions
    GET  /patient/list                   — list all preset ICU patients
    POST /patient/prognosis              — no-intervention severity score
    POST /patient/simulate-treatment     — single treatment projection
    POST /patient/compare-treatments     — rank all treatments
    POST /patient/{id}/observation       — ingest real-time vital + anomaly detection
    GET  /patient/{id}/profile           — full profile + trend analysis
    GET  /patient/{id}/progression       — 12-month deterioration timeline

Bug #12 fix: get_patient_context raises HTTPException(404) for missing patients.
Re-raised before generic except block everywhere so callers get proper 404, not 500.
"""

from __future__ import annotations

import logging

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from api.utils import get_patient_context, parse_vitals
from core.anomaly_detector import detect_anomaly
from core.confidence_gate import evaluate_confidence
from core.trend_analyzer import analyze_trends
from db.database import PatientProfile, PrognosisLog, VitalHistory, get_db
from ml.simulator import simulate_treatment, compare_all_treatments
from ml.treatment_config import TREATMENTS, TREATMENT_NAMES, TREATMENT_DESCRIPTIONS
from schemas.response_models import (
    PatientVitalsRequest,
    PrognosisResponse,
    SimulationRequest,
    VitalReading,
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/patient", tags=["ML Simulation"])

_PROGNOSIS_HORIZON = 6


def _risk_label(score: float) -> str:
    if score > 0.6:
        return "High"
    elif score > 0.3:
        return "Medium"
    return "Low"


def _vitals_rows_to_dicts(vitals_rows: list) -> list[dict]:
    return [
        {
            "blood_pressure": v.blood_pressure,
            "glucose":        v.glucose,
            "heart_rate":     v.heart_rate,
            "inflammation":   v.inflammation,
        }
        for v in vitals_rows
    ]


# ---------------------------------------------------------------------------
# Static routes — declared BEFORE /{patient_id}/... dynamic routes
# ---------------------------------------------------------------------------

@router.get("/treatments", summary="List all available treatments with clinical descriptions")
def get_available_treatments():
    return {
        "total":                len(TREATMENTS),
        "available_treatments": TREATMENTS,
        "display_names":        TREATMENT_NAMES,
        "descriptions":         TREATMENT_DESCRIPTIONS,
    }


@router.get("/list", summary="Get all preset ICU sepsis patients")
def list_patients(db: Session = Depends(get_db)):
    try:
        patients = db.query(PatientProfile).order_by(PatientProfile.patient_id).all()
        logger.info("Listed %d patients.", len(patients))
        return {
            "total": len(patients),
            "patients": [
                {
                    "patient_id":    p.patient_id,
                    "name":          p.name,
                    "age":           p.age,
                    "gender":        p.gender,
                    "med_condition": p.med_condition,
                    "genetic_risk":  p.genetic_risk,
                }
                for p in patients
            ],
        }
    except Exception:
        logger.exception("Error listing patients")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Could not retrieve patient list.",
        )


@router.post(
    "/prognosis",
    summary="Get no-intervention severity score for current vitals",
    response_model=PrognosisResponse,
    description=(
        f"Runs a {_PROGNOSIS_HORIZON}-month no-treatment projection and returns "
        "the mean risk score across the horizon as the severity estimate."
    ),
)
def get_prognosis(
    request: PatientVitalsRequest,
    db: Session = Depends(get_db),
) -> PrognosisResponse:
    try:
        age, genetic_risk = get_patient_context(request.patient_id, db)
        vitals = parse_vitals(request.vitals_history)

        sim    = simulate_treatment(vitals, age, genetic_risk, "no_intervention",
                                    future_steps=_PROGNOSIS_HORIZON)
        scores = [s["predicted_risk"] for s in sim["projected_vitals"]]
        score  = round(sum(scores) / len(scores), 4)
        risk   = _risk_label(score)

        interpretation = {
            "High":   "Patient shows high disease severity. Immediate intervention recommended.",
            "Medium": "Patient shows moderate severity. Close monitoring advised.",
            "Low":    "Patient shows low severity. Maintain current treatment practices.",
        }[risk]

        logger.info("Prognosis patient_id=%s score=%.4f risk=%s", request.patient_id, score, risk)

        log = PrognosisLog(
            patient_id=request.patient_id,
            severity_score=score,
            risk_level=risk,
            interpretation=interpretation,
            months_of_data=len(request.vitals_history),
        )
        db.add(log)
        db.commit()

        return PrognosisResponse(
            severity_score=score,
            risk_level=risk,
            interpretation=interpretation,
            months_of_data=len(request.vitals_history),
            horizon_months=_PROGNOSIS_HORIZON,
            saved_to_db=True,
        )

    except HTTPException:
        raise
    except Exception:
        logger.exception("Error in get_prognosis for patient_id=%s", request.patient_id)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Prognosis calculation failed. Please try again.",
        )


@router.post(
    "/simulate-treatment",
    summary="Simulate a specific treatment — 6-month projection with confidence gate",
)
def simulate(
    request: SimulationRequest,
    db: Session = Depends(get_db),
):
    try:
        if request.treatment not in TREATMENTS:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Unknown treatment '{request.treatment}'. Valid: {TREATMENTS}",
            )

        age, genetic_risk = get_patient_context(request.patient_id, db)
        vitals     = parse_vitals(request.vitals_history)
        sim_result = simulate_treatment(vitals, age, genetic_risk, request.treatment)

        confidence = evaluate_confidence(risk_uncertainty=sim_result["risk_uncertainty"])

        try:
            trends     = analyze_trends(vitals)
            trend_data = {
                "overall_direction": trends.overall_direction,
                "summary":           trends.summary,
                "per_vital": [
                    {
                        "vital":          t.vital,
                        "direction":      t.direction,
                        "rate_per_month": t.rate_per_month,
                        "acceleration":   t.acceleration,
                    }
                    for t in trends.trends
                ],
            }
        except Exception:
            logger.warning("Trend analysis skipped for patient_id=%s", request.patient_id)
            trend_data = None

        logger.info(
            "Simulation patient_id=%s treatment=%s risk=%.4f confidence=%s",
            request.patient_id, request.treatment,
            sim_result["final_risk_score"], confidence.confidence,
        )

        return {
            **sim_result,
            "confidence_gate": {
                "confidence":       confidence.confidence,
                "clinical_action":  confidence.clinical_action,
                "risk_uncertainty": confidence.risk_uncertainty,
                "threshold_used":   confidence.threshold_used,
                "explanation":      confidence.explanation,
            },
            "trend_analysis": trend_data,
        }

    except HTTPException:
        raise
    except Exception:
        logger.exception("Error in simulate patient_id=%s treatment=%s",
                         request.patient_id, request.treatment)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Treatment simulation failed. Please try again.",
        )


@router.post("/compare-treatments", summary="Run and rank all treatments for this patient")
def compare(
    request: PatientVitalsRequest,
    db: Session = Depends(get_db),
):
    try:
        age, genetic_risk = get_patient_context(request.patient_id, db)
        vitals  = parse_vitals(request.vitals_history)
        results = compare_all_treatments(vitals, age, genetic_risk)

        logger.info(
            "Compare treatments patient_id=%s best=%s",
            request.patient_id, results[0]["treatment"] if results else "none",
        )
        return {"ranked_treatments": results}

    except HTTPException:
        raise
    except Exception:
        logger.exception("Error in compare patient_id=%s", request.patient_id)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Treatment comparison failed. Please try again.",
        )


# ---------------------------------------------------------------------------
# Dynamic routes — /{patient_id}/...
# ---------------------------------------------------------------------------

@router.post(
    "/{patient_id}/observation",
    summary="Ingest real-time vital reading — auto-runs anomaly detection",
    description=(
        "Appends a new vital reading to the patient's timeline and automatically "
        "runs anomaly detection against their personal baseline. "
        "Returns anomaly result in the response — no separate call needed."
    ),
)
def add_realtime_observation(
    patient_id: int,
    reading: VitalReading,
    db: Session = Depends(get_db),
):
    try:
        profile = db.query(PatientProfile).filter(
            PatientProfile.patient_id == patient_id
        ).first()

        if not profile:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Patient {patient_id} not found.",
            )

        existing_vitals = (
            db.query(VitalHistory)
            .filter(VitalHistory.patient_id == patient_id)
            .order_by(VitalHistory.timestep)
            .all()
        )

        last_vital = existing_vitals[-1] if existing_vitals else None
        next_step  = (last_vital.timestep + 1) if last_vital else 0

        new_vital = VitalHistory(
            patient_id=patient_id,
            timestep=next_step,
            blood_pressure=reading.blood_pressure,
            glucose=reading.glucose,
            heart_rate=reading.heart_rate,
            inflammation=reading.inflammation,
        )
        db.add(new_vital)
        db.commit()

        logger.info("Observation ingested — patient_id=%d timestep=%d", patient_id, next_step)

        history_dicts    = _vitals_rows_to_dicts(existing_vitals)
        new_reading_dict = {
            "blood_pressure": reading.blood_pressure,
            "glucose":        reading.glucose,
            "heart_rate":     reading.heart_rate,
            "inflammation":   reading.inflammation,
        }

        anomaly = detect_anomaly(new_reading_dict, history_dicts)

        if anomaly.is_anomaly:
            logger.warning(
                "ANOMALY detected — patient_id=%d severity=%s vitals=%s",
                patient_id, anomaly.severity,
                [f.vital for f in anomaly.flagged_vitals],
            )

        return {
            "status":        "success",
            "next_timestep": next_step,
            "message": (
                f"Observation captured at timestep {next_step}. "
                "Digital Twin updated with new vital reading."
            ),
            "anomaly_detection": {
                "is_anomaly":      anomaly.is_anomaly,
                "severity":        anomaly.severity,
                "action_required": anomaly.action_required,
                "message":         anomaly.message,
                "flagged_vitals": [
                    {
                        "vital":    f.vital,
                        "z_score":  f.z_score,
                        "value":    f.value,
                        "baseline": f.baseline,
                    }
                    for f in anomaly.flagged_vitals
                ],
            },
        }

    except HTTPException:
        raise
    except Exception:
        logger.exception("Error ingesting observation for patient_id=%d", patient_id)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to save observation. Please try again.",
        )


@router.get(
    "/{patient_id}/profile",
    summary="Full patient profile, vital history, and trend analysis",
)
def get_patient_profile(
    patient_id: int,
    db: Session = Depends(get_db),
):
    try:
        profile = db.query(PatientProfile).filter(
            PatientProfile.patient_id == patient_id
        ).first()

        if not profile:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Patient {patient_id} not found.",
            )

        vitals_rows  = (
            db.query(VitalHistory)
            .filter(VitalHistory.patient_id == patient_id)
            .order_by(VitalHistory.timestep)
            .all()
        )
        vitals_dicts = _vitals_rows_to_dicts(vitals_rows)

        trend_data = None
        if len(vitals_dicts) >= 3:
            try:
                trends     = analyze_trends(vitals_dicts)
                trend_data = {
                    "overall_direction": trends.overall_direction,
                    "summary":           trends.summary,
                    "per_vital": [
                        {
                            "vital":          t.vital,
                            "direction":      t.direction,
                            "rate_per_month": t.rate_per_month,
                            "acceleration":   t.acceleration,
                        }
                        for t in trends.trends
                    ],
                }
            except Exception:
                logger.warning("Trend analysis failed for patient_id=%d", patient_id)

        logger.info("Profile fetched for patient_id=%d", patient_id)

        return {
            "patient_id":    profile.patient_id,
            "name":          profile.name,
            "age":           profile.age,
            "gender":        profile.gender,
            "med_condition": profile.med_condition,
            "weight":        profile.weight,
            "height":        profile.height,
            "genetic_risk":  profile.genetic_risk,
            "vital_history": [
                {
                    "timestep":       v.timestep,
                    "blood_pressure": v.blood_pressure,
                    "glucose":        v.glucose,
                    "heart_rate":     v.heart_rate,
                    "inflammation":   v.inflammation,
                }
                for v in vitals_rows
            ],
            "trend_analysis": trend_data,
        }

    except HTTPException:
        raise
    except Exception:
        logger.exception("Error fetching profile for patient_id=%d", patient_id)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Could not retrieve patient profile.",
        )


@router.get(
    "/{patient_id}/progression",
    summary="12-month disease progression timeline without treatment",
    description=(
        "Projects 12 future steps under no-treatment and buckets them into "
        "4 quarterly stages (M1-3, M3-6, M6-9, M9-12). Includes trend analysis "
        "on input history and confidence gate on the projection."
    ),
)
def get_progression(
    patient_id: int,
    db: Session = Depends(get_db),
):
    try:
        vitals_rows = (
            db.query(VitalHistory)
            .filter(VitalHistory.patient_id == patient_id)
            .order_by(VitalHistory.timestep)
            .all()
        )

        if not vitals_rows:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"No vitals found for patient {patient_id}.",
            )

        vitals           = _vitals_rows_to_dicts(vitals_rows)
        age, genetic_risk = get_patient_context(patient_id, db)

        sim       = simulate_treatment(vitals, age, genetic_risk, "no_intervention", future_steps=12)
        projected = sim["projected_vitals"]

        baseline_score = round(
            sum(p["predicted_risk"] for p in projected[:6]) / 6, 4
        )

        stages = []
        for label, months in [
            ("M1-3",  projected[0:3]),
            ("M3-6",  projected[3:6]),
            ("M6-9",  projected[6:9]),
            ("M9-12", projected[9:12]),
        ]:
            stage_risk = round(sum(m["predicted_risk"] for m in months) / len(months), 4)
            stages.append({
                "stage":            label,
                "severity_score":   stage_risk,
                "risk_level":       _risk_label(stage_risk),
                "risk_uncertainty": round(
                    sum(m["risk_uncertainty"] for m in months) / len(months), 4
                ),
                "avg_bp":      round(sum(m["blood_pressure"] for m in months) / len(months), 2),
                "avg_glucose": round(sum(m["glucose"]        for m in months) / len(months), 2),
                "avg_hr":      round(sum(m["heart_rate"]     for m in months) / len(months), 2),
                "avg_inflam":  round(sum(m["inflammation"]   for m in months) / len(months), 4),
            })

        confidence = evaluate_confidence(projected[-1]["risk_uncertainty"])

        trend_data = None
        if len(vitals) >= 3:
            try:
                trends     = analyze_trends(vitals)
                trend_data = {
                    "overall_direction": trends.overall_direction,
                    "summary":           trends.summary,
                }
            except Exception:
                pass

        logger.info(
            "Progression patient_id=%d baseline=%.4f confidence=%s",
            patient_id, baseline_score, confidence.confidence,
        )

        return {
            "patient_id":     patient_id,
            "baseline_score": baseline_score,
            "baseline_risk":  _risk_label(baseline_score),
            "scenario":       "no_intervention",
            "message":        "Projected deterioration without any intervention",
            "timeline":       stages,
            "confidence_gate": {
                "confidence":      confidence.confidence,
                "clinical_action": confidence.clinical_action,
                "explanation":     confidence.explanation,
            },
            "input_trend_analysis": trend_data,
        }

    except HTTPException:
        raise
    except Exception:
        logger.exception("Error in get_progression for patient_id=%d", patient_id)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Progression calculation failed. Please try again.",
        )
