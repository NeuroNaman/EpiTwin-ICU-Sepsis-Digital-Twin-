"""
core/trend_analyzer.py
=======================
Vital trend analysis using OLS linear regression slope.

Rate of change is often more clinically important than absolute values.
A WBC of 3.8 is concerning; a WBC of 3.8 AND rising at +0.1/hour is an
ICU emergency. This module surfaces that signal.

Uses OLS slope (not first-last delta) for robustness against outlier
readings at the boundaries of the observation window.

Minimum 3 readings required for stable trend estimation.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass

import numpy as np

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

VITALS: list[str] = ["blood_pressure", "glucose", "heart_rate", "inflammation"]

# For ICU sepsis patients, lower is better for all four vitals:
# lower BP toward normal (not too low), lower HR, lower glucose, lower WBC
_LOWER_IS_BETTER: dict[str, bool] = {
    "blood_pressure": True,   # recovering BP rises → worsening if falling further
    "glucose":        True,
    "heart_rate":     True,
    "inflammation":   True,
}

# Minimum rate of change (per timestep) to classify as non-stable
_STABILITY_THRESHOLD: dict[str, float] = {
    "blood_pressure": 0.5,    # mmHg/timestep
    "glucose":        1.0,    # mg/dL/timestep
    "heart_rate":     0.3,    # bpm/timestep
    "inflammation":   0.01,   # WBC units/timestep
}

_ACCEL_THRESHOLD: dict[str, float] = {
    "blood_pressure": 0.2,
    "glucose":        0.5,
    "heart_rate":     0.2,
    "inflammation":   0.005,
}


# ---------------------------------------------------------------------------
# Data Classes
# ---------------------------------------------------------------------------

@dataclass
class VitalTrend:
    vital:          str
    direction:      str    # "improving" | "worsening" | "stable"
    rate_per_month: float  # signed slope (positive = rising)
    acceleration:   float  # change in slope (positive = worsening faster)


@dataclass
class TrendAnalysisResult:
    overall_direction: str              # "improving" | "worsening" | "stable" | "mixed"
    trends:            list[VitalTrend]
    summary:           str


# ---------------------------------------------------------------------------
# Core Functions
# ---------------------------------------------------------------------------

def _linear_slope(values: list[float]) -> float:
    """OLS slope (units/timestep). Positive = rising."""
    n = len(values)
    if n < 2:
        return 0.0
    x = np.arange(n, dtype=float)
    y = np.array(values, dtype=float)
    x_mean = x.mean()
    y_mean = y.mean()
    num = float(np.sum((x - x_mean) * (y - y_mean)))
    den = float(np.sum((x - x_mean) ** 2))
    if abs(den) < 1e-9:
        return 0.0
    return num / den


def _classify_direction(slope: float, vital: str) -> str:
    threshold = _STABILITY_THRESHOLD[vital]
    if abs(slope) < threshold:
        return "stable"
    if _LOWER_IS_BETTER[vital]:
        return "improving" if slope < 0 else "worsening"
    return "improving" if slope > 0 else "worsening"


def _compute_acceleration(values: list[float]) -> float:
    """Acceleration = slope_2nd_half - slope_1st_half. Positive = worsening faster."""
    n = len(values)
    if n < 4:
        return 0.0
    mid = n // 2
    return round(_linear_slope(values[mid:]) - _linear_slope(values[:mid]), 4)


def _build_summary(trends: list[VitalTrend], overall: str) -> str:
    worsening    = [t for t in trends if t.direction == "worsening"]
    improving    = [t for t in trends if t.direction == "improving"]
    accelerating = [
        t for t in worsening
        if abs(t.acceleration) > _ACCEL_THRESHOLD.get(t.vital, 0.1)
    ]

    parts = []
    if overall == "improving":
        parts.append("Patient vitals are showing overall improvement.")
    elif overall == "worsening":
        parts.append("Patient vitals are deteriorating overall — review treatment plan.")
    elif overall == "stable":
        parts.append("Patient vitals are stable across all markers.")
    else:
        parts.append("Patient shows mixed vital trends.")

    if worsening:
        parts.append(f"Worsening: {', '.join(v.vital.replace('_', ' ') for v in worsening)}.")
    if improving:
        parts.append(f"Improving: {', '.join(v.vital.replace('_', ' ') for v in improving)}.")
    if accelerating:
        parts.append(
            f"Acceleration detected in: {', '.join(v.vital.replace('_', ' ') for v in accelerating)}"
            " — deterioration is speeding up."
        )

    return " ".join(parts)


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def analyze_trends(patient_vitals: list[dict]) -> TrendAnalysisResult:
    """
    Analyze vital sign trends from patient observation history.

    Args:
        patient_vitals: List of vital dicts (blood_pressure, glucose,
                        heart_rate, inflammation). Minimum 3 required.

    Returns:
        TrendAnalysisResult with per-vital trends and overall direction.

    Raises:
        ValueError: If fewer than 3 readings are provided.
    """
    if len(patient_vitals) < 3:
        raise ValueError(
            f"Trend analysis requires at least 3 readings, got {len(patient_vitals)}."
        )

    trends: list[VitalTrend] = []

    for vital in VITALS:
        values    = [float(v.get(vital, 0.0)) for v in patient_vitals]
        slope     = _linear_slope(values)
        accel     = _compute_acceleration(values)
        direction = _classify_direction(slope, vital)

        trends.append(VitalTrend(
            vital=vital,
            direction=direction,
            rate_per_month=round(slope, 4),
            acceleration=accel,
        ))

    counts = {
        "improving": sum(1 for t in trends if t.direction == "improving"),
        "worsening": sum(1 for t in trends if t.direction == "worsening"),
        "stable":    sum(1 for t in trends if t.direction == "stable"),
    }

    if counts["worsening"] > counts["improving"]:
        overall = "worsening"
    elif counts["improving"] > counts["worsening"]:
        overall = "improving"
    elif counts["stable"] == len(VITALS):
        overall = "stable"
    else:
        overall = "mixed"

    logger.debug(
        "Trend analysis — overall=%s improving=%d worsening=%d stable=%d",
        overall, counts["improving"], counts["worsening"], counts["stable"],
    )

    return TrendAnalysisResult(
        overall_direction=overall,
        trends=trends,
        summary=_build_summary(trends, overall),
    )
