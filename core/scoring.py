"""
core/scoring.py
================
Treatment scoring and ranking for the Digital Twin API.

Vital weights calibrated for ICU sepsis clinical priority:
    Blood pressure:  35% — haemodynamic instability is the primary driver
    Inflammation:    35% — WBC/SIRS criterion, directly reflects infection burden
    Heart rate:      20% — primary SIRS criterion
    Glucose:         10% — secondary marker in sepsis

Reference ranges match physionet_converter SCALE_CONFIG output bounds.
"""

from __future__ import annotations

import logging

from ml.simulator import compare_all_treatments

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Sepsis-calibrated clinical weights (must sum to 1.0)
# ---------------------------------------------------------------------------

_VITAL_WEIGHTS: dict[str, float] = {
    "blood_pressure": 0.35,
    "glucose":        0.10,
    "heart_rate":     0.20,
    "inflammation":   0.35,
}

# ICU reference ranges — match physionet_converter SCALE_CONFIG output bounds
_VITAL_RANGES: dict[str, tuple[float, float]] = {
    "blood_pressure": (60.0,  180.0),
    "glucose":        (70.0,  300.0),
    "heart_rate":     (45.0,  120.0),
    "inflammation":   (0.5,   4.0),
}


def _compute_vital_improvement(
    patient_vitals:   list[dict],
    projected_vitals: list[dict],
) -> float:
    """
    Weighted composite vital improvement score for ICU sepsis.

    For each vital:
        1. baseline = last observed value
        2. projected_mean = mean of projected steps
        3. normalised_delta = (baseline - projected_mean) / clinical_range
        4. weighted by sepsis clinical priority

    Positive = improvement, negative = worsening.
    """
    if not patient_vitals or not projected_vitals:
        return 0.0

    last_reading = patient_vitals[-1]
    score        = 0.0

    for vital, weight in _VITAL_WEIGHTS.items():
        baseline       = float(last_reading.get(vital, 0.0))
        projected_vals = [float(p.get(vital, baseline)) for p in projected_vitals]
        projected_mean = sum(projected_vals) / len(projected_vals)

        v_min, v_max   = _VITAL_RANGES[vital]
        clinical_range = v_max - v_min
        if clinical_range < 1e-6:
            continue

        normalised_delta = (baseline - projected_mean) / clinical_range
        score += weight * normalised_delta

    return round(score, 4)


def score_and_rank(
    patient_vitals: list[dict],
    age:            float = 55.0,
    genetic_risk:   float = 0.5,
) -> list[dict]:
    """
    Rank all ICU sepsis interventions by projected risk + vital improvement.

    Each result is enriched with:
        vital_improvement:  Sepsis-weighted composite improvement score
        uncertainty_score:  Mean MC Dropout uncertainty across projected steps
        final_score:        Final risk score (lower = better)

    Args:
        patient_vitals: Historical vital readings (minimum 3).
        age:            Patient age for personalisation.
        genetic_risk:   SOFA-derived severity proxy for personalisation.

    Returns:
        List of treatment result dicts sorted best → worst (lowest risk first).
    """
    ranked = compare_all_treatments(patient_vitals, age, genetic_risk)

    for result in ranked:
        projected = result.get("projected_vitals", [])

        result["vital_improvement"] = _compute_vital_improvement(
            patient_vitals, projected,
        )

        if projected:
            result["uncertainty_score"] = round(
                sum(p.get("risk_uncertainty", 0.0) for p in projected) / len(projected),
                4,
            )
        else:
            result["uncertainty_score"] = result.get("risk_uncertainty", 0.0)

        result["final_score"] = result["final_risk_score"]

        logger.debug(
            "Scored %s — risk=%.4f improvement=%.4f uncertainty=%.4f",
            result["treatment"],
            result["final_risk_score"],
            result["vital_improvement"],
            result["uncertainty_score"],
        )

    return ranked
