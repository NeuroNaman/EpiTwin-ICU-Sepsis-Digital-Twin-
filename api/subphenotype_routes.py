"""
api/subphenotype_routes.py
===========================
REST endpoints for sepsis subphenotyping.

Endpoints:
    GET  /phenotype/catalogue              — all 4 phenotype descriptions
    POST /phenotype/patient/{id}/classify  — classify patient → α/β/γ/δ
    POST /phenotype/classify               — classify raw vitals (no DB)
    GET  /phenotype/icu-overview           — phenotype distribution across all patients
"""

from __future__ import annotations

import logging

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field

from middleware.auth import verify_token

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/phenotype", tags=["🧬 Sepsis Subphenotyping"])


# ---------------------------------------------------------------------------
# Schemas
# ---------------------------------------------------------------------------

class AdHocPhenotypeRequest(BaseModel):
    vitals:       list[dict] = Field(...)
    age:          float      = Field(..., ge=0, le=120)
    genetic_risk: float      = Field(..., ge=0.0, le=1.0)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _load_patient_with_vitals(patient_id: int):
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


def _all_patients():
    from db.database import SessionLocal, PatientProfile, VitalHistory
    db = SessionLocal()
    try:
        profiles = db.query(PatientProfile).order_by(PatientProfile.patient_id).all()
        result = []
        for p in profiles:
            rows = (
                db.query(VitalHistory)
                .filter(VitalHistory.patient_id == p.patient_id)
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
            result.append((p, vitals))
        return result
    finally:
        db.close()


# ---------------------------------------------------------------------------
# Endpoints
# ---------------------------------------------------------------------------

@router.get("/catalogue", summary="All 4 sepsis phenotype definitions and treatment protocols")
def phenotype_catalogue(username: str = Depends(verify_token)):
    """
    Returns complete catalogue of Alpha, Beta, Gamma, Delta phenotypes
    with clinical characteristics, mortality estimates, recommended
    treatment approaches, and drug suggestions.
    """
    from core.subphenotyper import get_phenotype_catalogue
    return get_phenotype_catalogue()


@router.post(
    "/patient/{patient_id}/classify",
    summary="Classify patient into sepsis subphenotype (α/β/γ/δ)",
)
def classify_patient(
    patient_id: int,
    username:   str = Depends(verify_token),
):
    """
    Classifies a patient into one of 4 sepsis phenotypes based on
    their SOFA severity proxy, vital sign patterns, and age.

    Returns:
    - Primary phenotype with probability
    - Full probability distribution across all 4 phenotypes
    - Phenotype-specific treatment recommendation
    - Monitoring plan
    - Key drug suggestions
    """
    profile, vitals = _load_patient_with_vitals(patient_id)

    if not vitals:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"Patient {patient_id} has no vital history recorded.",
        )

    try:
        from core.subphenotyper import classify_patient as _classify
        result = _classify(vitals, float(profile.age), float(profile.genetic_risk))
    except Exception as e:
        logger.exception("Phenotype classification error: %s", e)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Classification failed: {e}",
        )

    return {
        "patient_id":    patient_id,
        "patient_name":  profile.name,
        "age":           profile.age,
        "condition":     profile.med_condition,
        "sofa_proxy":    float(profile.genetic_risk),
        **result,
    }


@router.post("/classify", summary="Classify raw vitals (no patient DB lookup required)")
def classify_adhoc(
    body:     AdHocPhenotypeRequest,
    username: str = Depends(verify_token),
):
    """Phenotype classification from raw vitals — useful for new/unknown patients."""
    try:
        from core.subphenotyper import classify_patient
        return classify_patient(body.vitals, body.age, body.genetic_risk)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(e))


@router.get("/icu-overview", summary="Phenotype distribution across all ICU patients")
def icu_phenotype_overview(username: str = Depends(verify_token)):
    """
    Classifies all 10 ICU patients and returns:
    - Distribution of phenotypes across the unit
    - Most critical phenotype (delta) patients flagged
    - ICU-level risk summary
    """
    from core.subphenotyper import classify_patient as _classify

    patients = _all_patients()
    classified = []
    phenotype_counts: dict[str, int] = {
        "alpha": 0, "beta": 0, "gamma": 0, "delta": 0,
    }
    critical_patients = []

    for profile, vitals in patients:
        if not vitals:
            continue
        try:
            result = _classify(vitals, float(profile.age), float(profile.genetic_risk))
            ph     = result["phenotype"]
            phenotype_counts[ph] += 1

            entry = {
                "patient_id":   profile.patient_id,
                "name":         profile.name,
                "age":          profile.age,
                "condition":    profile.med_condition,
                "phenotype":    ph,
                "label":        result["phenotype_info"]["label"],
                "probability":  result["probability"],
                "confidence":   result["confidence"],
                "colour":       result["phenotype_info"]["colour"],
                "mortality_range": result["phenotype_info"]["mortality_range"],
            }
            classified.append(entry)

            if ph == "delta":
                critical_patients.append(profile.name)

        except Exception as e:
            logger.warning("ICU overview classify error patient %d: %s",
                           profile.patient_id, e)

    total = len(classified)
    distribution = {
        p: {
            "count":   phenotype_counts[p],
            "percent": round(100 * phenotype_counts[p] / total, 1) if total else 0,
        }
        for p in ["alpha", "beta", "gamma", "delta"]
    }

    icu_risk = (
        "CRITICAL — multiple delta phenotype patients require immediate attention."
        if phenotype_counts["delta"] >= 3 else
        "HIGH — gamma/delta patients present. Escalation protocols active."
        if phenotype_counts["delta"] + phenotype_counts["gamma"] >= 4 else
        "MODERATE — mixed phenotype ICU. Standard monitoring protocols."
        if phenotype_counts["beta"] + phenotype_counts["gamma"] >= 4 else
        "STABLE — mostly alpha/beta phenotype patients."
    )

    return {
        "total_patients":     total,
        "phenotype_distribution": distribution,
        "icu_risk_summary":   icu_risk,
        "critical_patients":  critical_patients,
        "patients":           classified,
        "note": (
            "Phenotype classification is AI-assisted. Validate against "
            "lab values, ABG, and clinical assessment before acting."
        ),
    }
