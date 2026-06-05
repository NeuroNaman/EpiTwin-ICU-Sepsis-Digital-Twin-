"""
core/confidence_gate.py
========================
Converts MC Dropout uncertainty estimates into actionable clinical guidance.

Translates a raw uncertainty number (std dev of risk predictions across
N MC Dropout forward passes) into:
    - A confidence tier: HIGH / MEDIUM / LOW
    - A clinical action: Act / Monitor / Order More Tests
    - A plain-English explanation for the physician

Thresholds (relative to MIN_CONFIDENCE_THRESHOLD T from config):
    HIGH:   uncertainty ≤ T × 0.5    → safe to act immediately
    MEDIUM: T × 0.5 < uncertainty ≤ T → monitor patient response
    LOW:    uncertainty > T           → order additional diagnostics
"""

from __future__ import annotations

import logging
from dataclasses import dataclass

from core.config import settings

logger = logging.getLogger(__name__)


@dataclass
class ConfidenceGateResult:
    confidence:       str    # "HIGH" | "MEDIUM" | "LOW"
    clinical_action:  str    # "Act" | "Monitor" | "Order More Tests"
    risk_uncertainty: float
    threshold_used:   float
    explanation:      str


def evaluate_confidence(
    risk_uncertainty: float,
    threshold: float | None = None,
) -> ConfidenceGateResult:
    """
    Evaluate model confidence from MC Dropout uncertainty.

    Args:
        risk_uncertainty: Std dev of risk predictions (MC Dropout output).
        threshold:        Override for MIN_CONFIDENCE_THRESHOLD.

    Returns:
        ConfidenceGateResult with tier, action, and explanation.
    """
    T = threshold if threshold is not None else settings.MIN_CONFIDENCE_THRESHOLD
    uncertainty = round(float(risk_uncertainty), 4)

    if uncertainty <= T * 0.5:
        confidence      = "HIGH"
        clinical_action = "Act"
        explanation = (
            f"The model is highly confident in this recommendation "
            f"(uncertainty={uncertainty:.3f}, threshold={T:.3f}). "
            "Proceed with the recommended treatment plan."
        )
    elif uncertainty <= T:
        confidence      = "MEDIUM"
        clinical_action = "Monitor"
        explanation = (
            f"The model has moderate confidence (uncertainty={uncertainty:.3f}). "
            "Proceed with the recommendation but monitor the patient's response "
            "closely in the first 4–6 hours and reassess if improvement is not seen."
        )
    else:
        confidence      = "LOW"
        clinical_action = "Order More Tests"
        explanation = (
            f"The model's uncertainty is high (uncertainty={uncertainty:.3f}, "
            f"threshold={T:.3f}). This often occurs when the patient's vital "
            "profile is unusual or when historical data is limited. "
            "Consider ordering additional diagnostics (blood cultures, lactate, "
            "PCT) before committing to a treatment plan."
        )

    logger.debug(
        "Confidence gate — uncertainty=%.4f threshold=%.4f → %s (%s)",
        uncertainty, T, confidence, clinical_action,
    )

    return ConfidenceGateResult(
        confidence=confidence,
        clinical_action=clinical_action,
        risk_uncertainty=uncertainty,
        threshold_used=T,
        explanation=explanation,
    )
