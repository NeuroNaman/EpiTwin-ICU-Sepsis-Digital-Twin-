"""
api/second_opinion_routes.py
=============================
Second Opinion Mode — doctor override cost analysis.

Prefix: /second-opinion
Auth:   Required

Quantifies the clinical cost of a doctor overriding the AI recommendation.
Does NOT prevent the override — informs it with precise risk data.

Bug #12 fix: HTTPException from get_patient_context (404) was swallowed
by bare except block. Fixed by explicit re-raise before generic handler.

Threshold for "clinically dangerous" override: 10 percentage points.
"""

from __future__ import annotations

import logging

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from api.utils import get_patient_context, parse_vitals
from core.confidence_gate import evaluate_confidence
from core.scoring import score_and_rank
from db.database import get_db
from ml.treatment_config import TREATMENT_NAMES, TREATMENTS, validate_treatment
from schemas.response_models import (
    ConfidenceGateResult,
    SecondOpinionRequest,
    SecondOpinionResponse,
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/second-opinion", tags=["Second Opinion"])

_DANGEROUS_RISK_DELTA = 0.10   # 10 percentage points


def _fetch_vitals_from_db(patient_id: int | None, db: Session) -> list[dict]:
    """Auto-fetch stored vitals from DB for a patient."""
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
    "/override",
    summary="Quantify the clinical cost of overriding the AI recommendation",
    response_model=SecondOpinionResponse,
    description=(
        "The doctor provides their chosen treatment. The system returns a precise "
        "comparison showing the risk difference between the AI recommendation and "
        "the doctor's choice. Does not prevent the override — informs it."
    ),
)
def override_recommendation(
    request: SecondOpinionRequest,
    db: Session = Depends(get_db),
) -> SecondOpinionResponse:
    try:
        validate_treatment(request.doctor_chosen_treatment)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))

    try:
        age, genetic_risk = get_patient_context(request.patient_id, db)
        vitals = parse_vitals(request.vitals_history)
        # Auto-fetch from DB if frontend sent empty vitals_history
        if len(vitals) < 3 and request.patient_id:
            vitals = _fetch_vitals_from_db(request.patient_id, db)
        ranked  = score_and_rank(vitals, age=age, genetic_risk=genetic_risk)


        by_treatment = {r["treatment"]: r for r in ranked}
        recommended  = ranked[0]
        rec_key      = recommended["treatment"]
        doctor_key   = request.doctor_chosen_treatment

        if rec_key == doctor_key:
            doctor_result = recommended
            risk_increase = 0.0
            percent_worse = 0.0
            is_dangerous  = False
            summary       = (
                f"Your choice ({TREATMENT_NAMES[doctor_key]}) matches the AI "
                "recommendation. No additional risk associated with this decision."
            )
        else:
            doctor_result = by_treatment.get(doctor_key)
            if not doctor_result:
                raise HTTPException(
                    status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                    detail=f"Simulation for {doctor_key} not found in results.",
                )

            risk_recommended = recommended["final_risk_score"]
            risk_doctor      = doctor_result["final_risk_score"]
            risk_increase    = round(risk_doctor - risk_recommended, 4)
            percent_worse    = (
                round((risk_increase / risk_recommended) * 100, 1)
                if risk_recommended > 0 else 0.0
            )
            is_dangerous = risk_increase >= _DANGEROUS_RISK_DELTA

            if is_dangerous:
                summary = (
                    f"Clinical advisory: Choosing {TREATMENT_NAMES[doctor_key]} "
                    f"instead of {TREATMENT_NAMES[rec_key]} is projected to increase "
                    f"6-month risk by {risk_increase:.1%} ({percent_worse:+.1f}%). "
                    "This exceeds the clinical significance threshold. "
                    "Consider reviewing the patient's full profile before proceeding."
                )
            else:
                summary = (
                    f"Choosing {TREATMENT_NAMES[doctor_key]} instead of "
                    f"{TREATMENT_NAMES[rec_key]} carries a modest projected risk "
                    f"increase of {risk_increase:.1%} ({percent_worse:+.1f}%). "
                    "This difference is within acceptable clinical range."
                )

        confidence = evaluate_confidence(risk_uncertainty=doctor_result["risk_uncertainty"])

        logger.info(
            "Second opinion patient=%s recommended=%s doctor=%s risk_increase=%.4f dangerous=%s",
            request.patient_id, rec_key, doctor_key, risk_increase, is_dangerous,
        )

        return SecondOpinionResponse(
            recommended_treatment=rec_key,
            recommended_display_name=TREATMENT_NAMES[rec_key],
            doctor_choice=doctor_key,
            doctor_choice_display=TREATMENT_NAMES[doctor_key],
            risk_if_recommended=recommended["final_risk_score"],
            risk_if_overridden=doctor_result["final_risk_score"],
            absolute_risk_increase=risk_increase,
            percent_worse=percent_worse,
            is_override_dangerous=is_dangerous,
            confidence_gate=ConfidenceGateResult(
                confidence=confidence.confidence,
                clinical_action=confidence.clinical_action,
                risk_uncertainty=confidence.risk_uncertainty,
                threshold_used=confidence.threshold_used,
                explanation=confidence.explanation,
            ),
            plain_english_summary=summary,
        )

    except HTTPException:
        raise
    except Exception:
        logger.exception("Error in override_recommendation patient_id=%s", request.patient_id)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Second opinion analysis failed. Please try again.",
        )
