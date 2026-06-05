"""
api/utils.py
=============
Shared helper functions used across all API route files.
Pure functions — no side effects, independently testable.
"""

from __future__ import annotations

import logging

from sqlalchemy.orm import Session

logger = logging.getLogger(__name__)


def parse_vitals(vitals) -> list[dict]:
    """
    Convert a list of VitalReading Pydantic models into plain dicts
    for consumption by the ML simulator.

    Args:
        vitals: List of VitalReading schema objects.

    Returns:
        List of dicts with keys: blood_pressure, glucose, heart_rate, inflammation.
    """
    return [v.model_dump() for v in vitals]


def get_patient_context(
    patient_id: int | None,
    db: Session,
) -> tuple[float, float]:
    """
    Return (age, genetic_risk) for personalised CATE treatment simulation.

    Reads from DB when patient_id is provided.
    Falls back to population averages for anonymous requests.

    Population averages:
        age=50.0          — median adult ICU patient age
        genetic_risk=0.5  — mid-range SOFA proxy, no prior information

    Args:
        patient_id: DB patient ID, or None for anonymous requests.
        db:         Active SQLAlchemy session.

    Returns:
        Tuple of (age: float, genetic_risk: float).

    Raises:
        HTTPException 404: If patient_id is provided but not found in DB.
    """
    if patient_id is not None:
        from fastapi import HTTPException, status
        from db.database import PatientProfile

        profile = (
            db.query(PatientProfile)
            .filter(PatientProfile.patient_id == patient_id)
            .first()
        )
        if profile:
            logger.debug(
                "Patient context loaded — id=%d age=%.0f sofa_proxy=%.2f",
                patient_id, profile.age, profile.genetic_risk,
            )
            return float(profile.age), float(profile.genetic_risk)

        logger.warning("Patient ID %d not found in DB.", patient_id)
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Patient {patient_id} not found in the database.",
        )

    return 50.0, 0.5
