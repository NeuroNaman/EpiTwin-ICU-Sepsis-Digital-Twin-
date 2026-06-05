"""
core/counterfactual.py
=======================
Counterfactual reasoning engine — "What if we had acted earlier?"

Computes two parallel trajectories from a common branching point:
  1. Actual:          no-intervention projection from intervention_at
  2. Counterfactual:  chosen treatment applied from intervention_at

The difference quantifies the clinical benefit of earlier action.

Example:
    result = compute_counterfactual(
        patient_vitals, age=58, genetic_risk=0.72,
        treatment="antibiotics", intervention_at=6
    )
    # → "Intervening at timestep 6 with antibiotics would have
    #    reduced sepsis risk by 22.3% (NNT ≈ 4.5)"

Clinical framing:
    risk_reduction:   raw probability drop  (e.g. 0.223)
    nnt:              number-needed-to-treat (1 / risk_reduction)
    attributable_mortality_reduction: percentage point mortality benefit
                      using Sepsis-3 30-day mortality approximation.
"""

from __future__ import annotations

import logging
from pathlib import Path

import numpy as np

from ml.treatment_config import TREATMENTS, TREATMENT_NAMES, validate_treatment

logger = logging.getLogger(__name__)

BASE_DIR       = Path(__file__).resolve().parent.parent
LSTM_MODEL_PATH = BASE_DIR / "models" / "lstm_model.keras"
TFT_MODEL_PATH  = BASE_DIR / "models" / "tft_model.keras"

# Sepsis-3 approximate 30-day mortality coefficients
# Used to translate risk score reduction → mortality benefit estimate
_MORTALITY_SLOPE     = 0.55   # mortality ≈ 0.55 × risk_score
_MORTALITY_INTERCEPT = 0.04   # baseline floor (~4% even at low risk)


def _run_simulation(
    vitals:       list[dict],
    age:          float,
    genetic_risk: float,
    treatment:    str,
    future_steps: int,
    use_tft:      bool,
) -> dict:
    """Run simulator — TFT preferred, then LSTM, then heuristic fallback."""
    # Try TFT first if requested and model file exists
    if use_tft and TFT_MODEL_PATH.exists():
        try:
            from ml.tft_simulator import simulate_tft
            return simulate_tft(vitals, age, genetic_risk, treatment, future_steps)
        except Exception as e:
            logger.warning("TFT load failed (%s), falling back to LSTM/heuristic.", e)

    # Try LSTM
    try:
        from ml.simulator import simulate_treatment
        return simulate_treatment(vitals, age, genetic_risk, treatment, future_steps)
    except Exception as e:
        logger.warning("LSTM load failed (%s), using heuristic fallback.", e)

    # Final fallback: pure clinical heuristic (no model files needed)
    from ml.simulator import _simulate_fallback
    return _simulate_fallback(vitals, age, genetic_risk, treatment, future_steps)


def compute_counterfactual(
    patient_vitals:     list[dict],
    age:                float,
    genetic_risk:       float,
    treatment:          str,
    intervention_at:    int,
    future_steps:       int = 6,
    prefer_tft:         bool = True,
) -> dict:
    """
    Compute counterfactual vs actual trajectories.

    Args:
        patient_vitals:   Full vital history (list of dicts)
        age:              Patient age
        genetic_risk:     SOFA severity proxy (0.0–1.0)
        treatment:        Counterfactual treatment key (e.g. "antibiotics")
        intervention_at:  Index into patient_vitals where intervention is applied.
                          0 = from the very first reading.
                          len(vitals)-1 = from the last reading (no counterfactual gain).
        future_steps:     How many steps to project forward (default 6)
        prefer_tft:       Use TFT if available, else LSTM

    Returns:
        dict with both trajectories, risk delta, NNT, and clinical interpretation.
    """
    validate_treatment(treatment)

    n = len(patient_vitals)
    # Clamp intervention index
    intervention_at = max(0, min(intervention_at, n - 1))

    # History available at the moment of intervention
    pre_history = patient_vitals[:intervention_at + 1]
    if len(pre_history) < 3:
        # Not enough context — use entire history as starting point
        pre_history = patient_vitals

    use_tft = prefer_tft and TFT_MODEL_PATH.exists()
    model_used = "TFT_v1" if use_tft else "LSTM_v2"

    # ── Actual: no-intervention from branch point ──────────────────────────
    actual_sim = _run_simulation(
        pre_history, age, genetic_risk, "no_intervention", future_steps, use_tft,
    )

    # ── Counterfactual: chosen treatment from branch point ─────────────────
    cf_sim = _run_simulation(
        pre_history, age, genetic_risk, treatment, future_steps, use_tft,
    )

    # ── Metrics ────────────────────────────────────────────────────────────
    actual_final_risk = actual_sim["final_risk_score"]
    cf_final_risk     = cf_sim["final_risk_score"]
    risk_reduction    = round(actual_final_risk - cf_final_risk, 4)

    # Per-step risk delta
    step_deltas = []
    for i, (a, c) in enumerate(
        zip(actual_sim["projected_vitals"], cf_sim["projected_vitals"])
    ):
        step_deltas.append({
            "step":              i + 1,
            "actual_risk":       round(a["predicted_risk"], 4),
            "counterfactual_risk": round(c["predicted_risk"], 4),
            "risk_delta":        round(a["predicted_risk"] - c["predicted_risk"], 4),
        })

    # NNT (Number Needed to Treat)
    nnt = round(1.0 / risk_reduction, 1) if risk_reduction > 0.01 else None

    # Mortality estimate
    actual_mortality = round(
        min(1.0, _MORTALITY_SLOPE * actual_final_risk + _MORTALITY_INTERCEPT), 3
    )
    cf_mortality = round(
        min(1.0, _MORTALITY_SLOPE * cf_final_risk + _MORTALITY_INTERCEPT), 3
    )
    mortality_reduction = round(actual_mortality - cf_mortality, 3)

    # ── Attribution & Interpretation ────────────────────────────────────────
    steps_gained = n - 1 - intervention_at  # how many steps "earlier"
    trt_name     = TREATMENT_NAMES.get(treatment, treatment)

    if risk_reduction > 0.25:
        attribution = "High Benefit"
        colour      = "#22c55e"  # green
        interpretation = (
            f"Intervening with {trt_name} at timestep {intervention_at} "
            f"would have reduced sepsis risk by {risk_reduction:.1%} "
            f"(NNT ≈ {nnt}). This represents a "
            f"{mortality_reduction:.1%} estimated reduction in 30-day mortality — "
            f"a clinically significant early intervention benefit. "
            f"Acting {steps_gained} step(s) earlier is strongly recommended in future cases."
        )
    elif risk_reduction > 0.10:
        attribution = "Moderate Benefit"
        colour      = "#f59e0b"  # amber
        interpretation = (
            f"Earlier {trt_name} at timestep {intervention_at} would have "
            f"reduced sepsis risk by {risk_reduction:.1%} "
            f"(NNT ≈ {nnt}). Estimated mortality reduction: {mortality_reduction:.1%}. "
            f"Earlier intervention provides meaningful clinical benefit — "
            f"time-to-antibiotic protocols should be reviewed."
        )
    elif risk_reduction > 0.01:
        attribution = "Marginal Benefit"
        colour      = "#6b7280"  # grey
        interpretation = (
            f"Earlier {trt_name} provides a small risk reduction of {risk_reduction:.1%}. "
            f"The patient's trajectory would be modestly improved. "
            f"Current timing may be clinically acceptable given this profile."
        )
    else:
        attribution = "No Significant Benefit" if risk_reduction >= 0 else "Adverse Effect"
        colour      = "#ef4444"  # red
        interpretation = (
            f"Earlier {trt_name} would not have meaningfully improved outcomes "
            f"(risk change: {risk_reduction:+.1%}). "
            f"The patient's condition at timestep {intervention_at} may not have "
            f"responded to this treatment. Alternative interventions should be considered."
        )

    return {
        "patient_summary": {
            "age":          age,
            "genetic_risk": genetic_risk,
            "total_steps":  n,
        },
        "counterfactual_scenario": {
            "treatment":         treatment,
            "treatment_name":    trt_name,
            "intervention_at":   intervention_at,
            "steps_gained":      steps_gained,
            "model_used":        model_used,
        },
        "actual_trajectory":         actual_sim["projected_vitals"],
        "counterfactual_trajectory": cf_sim["projected_vitals"],
        "step_deltas":               step_deltas,
        "metrics": {
            "actual_final_risk":        actual_final_risk,
            "counterfactual_final_risk": cf_final_risk,
            "risk_reduction":            risk_reduction,
            "risk_reduction_pct":        f"{risk_reduction:.1%}",
            "nnt":                       nnt,
            "actual_mortality_estimate":     actual_mortality,
            "cf_mortality_estimate":         cf_mortality,
            "mortality_reduction_estimate":  mortality_reduction,
        },
        "attribution":   attribution,
        "colour":        colour,
        "interpretation": interpretation,
        "disclaimer": (
            "Counterfactual estimates are model-derived projections. "
            "They should inform, not replace, clinical judgment."
        ),
    }


def bulk_counterfactual(
    patient_vitals: list[dict],
    age:            float,
    genetic_risk:   float,
    future_steps:   int = 6,
    prefer_tft:     bool = True,
) -> list[dict]:
    """
    Run counterfactual analysis for ALL treatments at ALL intervention points.

    Returns a ranked table of (treatment × timestep) → risk_reduction.
    Useful for identifying the single best "what if" scenario.
    """
    n = len(patient_vitals)
    results = []

    for trt in TREATMENTS:
        if trt == "no_intervention":
            continue
        for t in range(min(n, 10)):
            try:
                r = compute_counterfactual(
                    patient_vitals, age, genetic_risk,
                    trt, t, future_steps, prefer_tft,
                )
                results.append({
                    "treatment":      trt,
                    "intervention_at": t,
                    "risk_reduction": r["metrics"]["risk_reduction"],
                    "attribution":    r["attribution"],
                })
            except Exception as e:
                logger.debug("Bulk CF error trt=%s t=%d: %s", trt, t, e)

    results.sort(key=lambda x: x["risk_reduction"], reverse=True)
    return results
