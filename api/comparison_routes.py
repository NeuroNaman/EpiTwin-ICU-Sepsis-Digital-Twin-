"""
api/comparison_routes.py
=========================
Treatment Comparison routes.

Prefix: /compare
Auth:   Required (inherited from app-level dependency)

Bug #4 fix: SimulationRecord now constructed explicitly via Pydantic model
so validation, coercion, and datetime serialization are guaranteed correct.
"""

from __future__ import annotations

import json
import logging

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from api.utils import get_patient_context, parse_vitals
from core.scoring import score_and_rank
from db.database import PatientProfile, SimulationResult, get_db
from ml.treatment_config import TREATMENT_NAMES, TREATMENTS
from schemas.response_models import (
    PatientVitalsRequest,
    QuickVerdictResponse,
    RankedTreatmentsResponse,
    SimulationHistoryResponse,
    SimulationRecord,
    TreatmentListResponse,
    TreatmentSummary,
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/compare", tags=["Treatment Comparison"])


@router.get(
    "/treatments",
    summary="List all available treatments",
    response_model=TreatmentListResponse,
)
def list_treatments() -> TreatmentListResponse:
    return TreatmentListResponse(
        total=len(TREATMENTS),
        treatments=[TreatmentSummary(key=t, name=TREATMENT_NAMES[t]) for t in TREATMENTS],
    )


def _fetch_vitals_from_db(patient_id: int | None, db: Session) -> list[dict]:
    """Auto-fetch stored vitals from DB for a patient (used when vitals_history is empty)."""
    if not patient_id:
        return []
    from db.database import VitalHistory
    rows = (
        db.query(VitalHistory)
        .filter(VitalHistory.patient_id == patient_id)
        .order_by(VitalHistory.timestep)
        .all()
    )
    return [
        {"blood_pressure": v.blood_pressure, "glucose": v.glucose,
         "heart_rate": v.heart_rate, "inflammation": v.inflammation}
        for v in rows
    ]


@router.post(
    "/ranked",
    summary="Rank all treatments by projected 6-month risk — saved to history",
    response_model=RankedTreatmentsResponse,
)
def get_ranked_treatments(
    request: PatientVitalsRequest,
    db: Session = Depends(get_db),
) -> RankedTreatmentsResponse:
    try:
        age, genetic_risk = get_patient_context(request.patient_id, db)
        vitals = parse_vitals(request.vitals_history)
        # Auto-fetch from DB if frontend sent empty vitals_history
        if len(vitals) < 3 and request.patient_id:
            vitals = _fetch_vitals_from_db(request.patient_id, db)
        ranked  = score_and_rank(vitals, age=age, genetic_risk=genetic_risk)
        best    = ranked[0]

        logger.info(
            "Ranked treatments patient_id=%s best=%s risk=%.4f",
            request.patient_id, best["treatment"], best["final_risk_score"],
        )

        result = SimulationResult(
            patient_id=request.patient_id,
            best_treatment=best["treatment"],
            baseline_severity=best["baseline_risk"],
            projected_severity=best["final_risk_score"],
            improvement=best["improvement"],
            final_score=best["final_score"],
            full_results=json.dumps(ranked, default=str),
        )
        db.add(result)
        db.commit()

        return RankedTreatmentsResponse(
            total_treatments=len(ranked),
            best_treatment=best["treatment"],
            best_display_name=TREATMENT_NAMES[best["treatment"]],
            months_of_data=len(request.vitals_history),
            saved_to_db=True,
            ranked_treatments=ranked,
        )

    except HTTPException:
        raise
    except Exception:
        logger.exception("Error in get_ranked_treatments patient_id=%s", request.patient_id)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Treatment ranking failed. Please try again.",
        )


@router.post(
    "/quick-verdict",
    summary="Single best treatment recommendation with plain-English explanation",
    response_model=QuickVerdictResponse,
)
def quick_verdict(
    request: PatientVitalsRequest,
    db: Session = Depends(get_db),
) -> QuickVerdictResponse:
    try:
        age, genetic_risk = get_patient_context(request.patient_id, db)
        vitals = parse_vitals(request.vitals_history)
        if len(vitals) < 3 and request.patient_id:
            vitals = _fetch_vitals_from_db(request.patient_id, db)
        ranked  = score_and_rank(vitals, age=age, genetic_risk=genetic_risk)
        best    = ranked[0]

        pct_improvement = (
            round((best["improvement"] / best["baseline_risk"]) * 100, 1)
            if best["baseline_risk"] > 0 else 0.0
        )

        logger.info(
            "Quick verdict patient_id=%s %s (%.1f%% improvement)",
            request.patient_id, best["treatment"], pct_improvement,
        )

        return QuickVerdictResponse(
            recommended_treatment=best["treatment"],
            display_name=TREATMENT_NAMES[best["treatment"]],
            baseline_risk=best["baseline_risk"],
            projected_risk=best["final_risk_score"],
            absolute_improvement=best["improvement"],
            percent_improvement=pct_improvement,
            uncertainty=best["risk_uncertainty"],
            summary=(
                f"{TREATMENT_NAMES[best['treatment']]} is the best option. "
                f"Projected 6-month risk reduces from {best['baseline_risk']:.1%} "
                f"to {best['final_risk_score']:.1%} "
                f"({pct_improvement:+.1f}% improvement)."
            ),
        )

    except HTTPException:
        raise
    except Exception:
        logger.exception("Error in quick_verdict patient_id=%s", request.patient_id)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Quick verdict failed. Please try again.",
        )


@router.get(
    "/history",
    summary="All past simulation results, newest first",
    response_model=SimulationHistoryResponse,
)
def get_history(db: Session = Depends(get_db)) -> SimulationHistoryResponse:
    """
    Bug #4 fix: Constructs SimulationRecord Pydantic models explicitly
    so datetime serialization and None handling are correct on all backends.
    """
    try:
        results = (
            db.query(SimulationResult)
            .order_by(SimulationResult.created_at.desc())
            .all()
        )

        logger.info("Fetched %d simulation history records.", len(results))

        simulation_records = [
            SimulationRecord(
                id=r.id,
                patient_id=r.patient_id,
                best_treatment=r.best_treatment,
                display_name=TREATMENT_NAMES.get(r.best_treatment, r.best_treatment),
                baseline_severity=r.baseline_severity,
                projected_severity=r.projected_severity,
                improvement=r.improvement,
                timestamp=r.created_at,
            )
            for r in results
        ]

        return SimulationHistoryResponse(total=len(simulation_records), simulations=simulation_records)

    except HTTPException:
        raise
    except Exception:
        logger.exception("Error fetching simulation history")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Could not retrieve simulation history.",
        )
