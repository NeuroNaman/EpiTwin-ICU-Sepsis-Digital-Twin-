"""
core/anomaly_detector.py
=========================
Real-time anomaly detection for incoming ICU vital readings.

Compares each new vital against the patient's personal baseline using
z-score analysis. Personal baseline is more sensitive than population
norms — catches deterioration relative to what is normal for THIS patient.

Clinical thresholds (z-score based):
    ≥ 2.5 → mild
    ≥ 3.0 → moderate (flag for review)
    ≥ 4.0 → severe   (immediate action required)

Called automatically on every POST /patient/{id}/observation.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field

import numpy as np

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

VITALS: list[str] = ["blood_pressure", "glucose", "heart_rate", "inflammation"]

_Z_MILD     = 2.5
_Z_MODERATE = 3.0
_Z_SEVERE   = 4.0
_MIN_HISTORY = 3

_VITAL_LABELS: dict[str, str] = {
    "blood_pressure": "Blood pressure",
    "glucose":        "Glucose",
    "heart_rate":     "Heart rate",
    "inflammation":   "WBC/Inflammation",
}


# ---------------------------------------------------------------------------
# Data Classes
# ---------------------------------------------------------------------------

@dataclass
class VitalAnomaly:
    vital:    str
    z_score:  float
    value:    float
    baseline: float   # patient's personal mean


@dataclass
class AnomalyDetectionResult:
    is_anomaly:      bool
    severity:        str                    # "none" | "mild" | "moderate" | "severe"
    flagged_vitals:  list[VitalAnomaly]     = field(default_factory=list)
    message:         str                    = ""
    action_required: bool                   = False


# ---------------------------------------------------------------------------
# Internal Helpers
# ---------------------------------------------------------------------------

def _compute_z_score(value: float, history: list[float]) -> tuple[float, float]:
    """Z-score of new reading vs patient's personal history."""
    arr  = np.array(history, dtype=float)
    mean = float(arr.mean())
    ddof = 1 if len(arr) >= 10 else 0
    std  = float(arr.std(ddof=ddof))

    if std < 1e-6:
        z = abs(value - mean) * 100.0
    else:
        z = abs(float(value) - mean) / std

    return round(z, 3), round(mean, 3)


def _classify_severity(max_z: float) -> str:
    if max_z >= _Z_SEVERE:
        return "severe"
    if max_z >= _Z_MODERATE:
        return "moderate"
    if max_z >= _Z_MILD:
        return "mild"
    return "none"


def _build_message(flagged: list[VitalAnomaly], severity: str) -> str:
    if not flagged:
        return "All vitals are within the patient's normal range."

    vital_names = ", ".join(
        f"{_VITAL_LABELS[a.vital]} ({a.value:.1f}, z={a.z_score:.1f}σ)"
        for a in flagged
    )

    if severity == "severe":
        return (
            f"SEVERE ANOMALY DETECTED: {vital_names}. "
            "Immediate clinical review required."
        )
    if severity == "moderate":
        return (
            f"Anomaly detected in: {vital_names}. "
            "Clinical review recommended before next assessment."
        )
    return (
        f"Mild deviation detected in: {vital_names}. "
        "Monitor closely at next reading."
    )


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def detect_anomaly(
    new_reading:     dict,
    patient_history: list[dict],
) -> AnomalyDetectionResult:
    """
    Detect whether a new vital reading is anomalous relative to
    the patient's personal baseline history.

    Args:
        new_reading:     Dict with keys: blood_pressure, glucose,
                         heart_rate, inflammation.
        patient_history: List of historical reading dicts (same format).
                         Minimum _MIN_HISTORY readings required.

    Returns:
        AnomalyDetectionResult with flagged vitals, severity, message.
    """
    if len(patient_history) < _MIN_HISTORY:
        logger.warning(
            "Anomaly detection skipped — only %d readings (need %d).",
            len(patient_history), _MIN_HISTORY,
        )
        return AnomalyDetectionResult(
            is_anomaly=False,
            severity="none",
            message=(
                f"Insufficient history for anomaly detection "
                f"({len(patient_history)}/{_MIN_HISTORY} readings available)."
            ),
            action_required=False,
        )

    flagged: list[VitalAnomaly] = []
    max_z = 0.0

    for vital in VITALS:
        new_value = new_reading.get(vital)
        if new_value is None:
            continue

        history_values = [
            float(h[vital]) for h in patient_history
            if vital in h and h[vital] is not None
        ]

        if len(history_values) < _MIN_HISTORY:
            continue

        z_score, baseline = _compute_z_score(float(new_value), history_values)
        max_z = max(max_z, z_score)

        if z_score >= _Z_MILD:
            flagged.append(VitalAnomaly(
                vital=vital,
                z_score=z_score,
                value=float(new_value),
                baseline=baseline,
            ))
            logger.info(
                "Vital anomaly — %s: value=%.2f baseline=%.2f z=%.2f",
                vital, new_value, baseline, z_score,
            )

    severity        = _classify_severity(max_z)
    is_anomaly      = len(flagged) > 0
    action_required = severity in ("moderate", "severe")
    message         = _build_message(flagged, severity)

    return AnomalyDetectionResult(
        is_anomaly=is_anomaly,
        severity=severity,
        flagged_vitals=flagged,
        message=message,
        action_required=action_required,
    )
