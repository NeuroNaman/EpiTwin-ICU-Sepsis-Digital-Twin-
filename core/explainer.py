"""
core/explainer.py
==================
SHAP-based explainability for Digital Twin treatment recommendations.

Uses KernelExplainer with a REAL background dataset saved from training
(shap_background.pkl — 100 scaled ICU samples from the best CV fold).

Feature vector layout (must match train.py and simulator.py):
    [vitals_flattened (12×4 = 48), age, genetic_risk,
     trt_antibiotics, trt_iv_fluids, trt_vasopressors, trt_no_intervention]
    Total: 54 features

All plain-English explanations use ICU sepsis clinical terminology.
"""

from __future__ import annotations

import logging
import pickle
from pathlib import Path
from typing import Any

import numpy as np

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------------

BASE_DIR             = Path(__file__).resolve().parent.parent
MODEL_PATH           = BASE_DIR / "models" / "lstm_model.keras"
SCALER_PATH          = BASE_DIR / "models" / "scalers.pkl"
SHAP_BACKGROUND_PATH = BASE_DIR / "models" / "shap_background.pkl"

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

VITALS:      list[str] = ["blood_pressure", "glucose", "heart_rate", "inflammation"]
_SEQ_LEN    = 12
_NUM_VITALS = 4

_VITAL_LABELS: dict[str, str] = {
    "blood_pressure": "Systolic Blood Pressure",
    "glucose":        "Blood Glucose",
    "heart_rate":     "Heart Rate",
    "inflammation":   "WBC / Inflammation Marker",
}

# ---------------------------------------------------------------------------
# Sepsis-specific clinical direction explanations
# ---------------------------------------------------------------------------

_HIGH_VALUE_INCREASES_RISK: dict[str, str] = {
    "age":            "Older age is associated with higher sepsis severity and worse ICU outcomes.",
    "genetic_risk":   "High SOFA severity proxy indicates significant multi-organ dysfunction, "
                      "reducing treatment efficacy and increasing sepsis mortality risk.",
    "blood_pressure": "Low or falling systolic blood pressure indicates haemodynamic instability "
                      "and septic shock — a critical indicator requiring vasopressor assessment.",
    "glucose":        "Dysglycaemia (high or volatile glucose) indicates metabolic stress "
                      "and is a marker of sepsis severity.",
    "heart_rate":     "Tachycardia is a primary SIRS criterion and indicates cardiovascular "
                      "stress consistent with sepsis progression.",
    "inflammation":   "Elevated WBC (leukocytosis or leukopenia) is a core diagnostic criterion "
                      "for sepsis and systemic inflammatory response syndrome.",
}

_LOW_VALUE_DECREASES_RISK: dict[str, str] = {
    "age":            "Younger age is associated with better physiological reserve "
                      "and improved sepsis survival outcomes.",
    "genetic_risk":   "Low SOFA severity proxy indicates preserved organ function — "
                      "the patient is likely responding well to current interventions.",
    "blood_pressure": "Stable or recovering blood pressure indicates haemodynamic stabilisation "
                      "and positive response to fluid or vasopressor therapy.",
    "glucose":        "Controlled glucose levels indicate metabolic stability "
                      "and reduced systemic stress response.",
    "heart_rate":     "Normalising heart rate indicates reduced cardiovascular stress "
                      "and improving haemodynamic status.",
    "inflammation":   "Normalising WBC count indicates resolving systemic inflammation "
                      "and positive response to antibiotic therapy.",
}

from ml.treatment_config import TREATMENTS, TREATMENT_NAMES  # noqa: E402

# ---------------------------------------------------------------------------
# Lazy-Loaded State
# ---------------------------------------------------------------------------

_explainer:    Any | None = None
_scalers:      dict | None = None
_background_X: np.ndarray | None = None
_model:        Any | None = None


def _load_explainer_artifacts() -> None:
    """Lazy-load model, scalers, and SHAP explainer on first call."""
    global _explainer, _scalers, _background_X, _model

    if _explainer is not None:
        return

    try:
        import shap
        import tensorflow as tf
    except ImportError as e:
        raise ImportError(
            f"Required package not installed: {e}. "
            "Run: pip install shap tensorflow"
        ) from e

    for path, label in [
        (MODEL_PATH, "Model (run: python -m ml.train)"),
        (SCALER_PATH, "Scalers (run: python -m ml.train)"),
        (SHAP_BACKGROUND_PATH, "SHAP background (run: python -m ml.train)"),
    ]:
        if not path.exists():
            raise RuntimeError(f"{label} not found at {path}.")

    logger.info("Loading explainer artifacts (first call — may take ~5s)...")
    try:
        from ml.train import focal_loss, _FOCAL_GAMMA, _FOCAL_ALPHA
        fn_name = focal_loss(_FOCAL_GAMMA, _FOCAL_ALPHA).__name__
        _model = tf.keras.models.load_model(
            MODEL_PATH,
            custom_objects={fn_name: focal_loss(_FOCAL_GAMMA, _FOCAL_ALPHA)},
        )
    except Exception:
        # compile=False skips deserializing custom loss — safe for inference/SHAP
        _model = tf.keras.models.load_model(MODEL_PATH, compile=False)
        logger.info("Loaded model with compile=False for SHAP from %s", MODEL_PATH)

    with open(SCALER_PATH, "rb") as f:
        _scalers = pickle.load(f)

    with open(SHAP_BACKGROUND_PATH, "rb") as f:
        _background_X = pickle.load(f)

    logger.info("SHAP background loaded — shape: %s", _background_X.shape)

    def _risk_predict_fn(X: np.ndarray) -> np.ndarray:
        vit_flat = X[:, : _SEQ_LEN * _NUM_VITALS]
        sta      = X[:, _SEQ_LEN * _NUM_VITALS:]
        vit      = vit_flat.reshape(-1, _NUM_VITALS)
        vit      = _scalers["vit_scaler"].transform(vit)
        vit      = vit.reshape(-1, _SEQ_LEN, _NUM_VITALS)
        sta      = _scalers["sta_scaler"].transform(sta)
        preds    = _model.predict(
            {"vitals_input": vit, "static_input": sta}, verbose=0,
        )
        return preds[1].flatten()

    _explainer = shap.KernelExplainer(
        _risk_predict_fn,
        shap.sample(_background_X, min(50, len(_background_X))),
    )
    logger.info("SHAP KernelExplainer initialised with real ICU background data.")


# ---------------------------------------------------------------------------
# Feature Vector Builder
# ---------------------------------------------------------------------------

def _build_flat_feature_vector(
    patient_vitals: list[dict],
    age:            float,
    genetic_risk:   float,
    treatment:      str,
) -> np.ndarray:
    """Build flat feature vector for SHAP. Layout: [vitals(48), age, genetic_risk, onehots(4)]"""
    seq = np.array(
        [[v[vital] for vital in VITALS] for v in patient_vitals],
        dtype=np.float32,
    )
    if len(seq) < _SEQ_LEN:
        pad = np.zeros((_SEQ_LEN - len(seq), _NUM_VITALS), dtype=np.float32)
        seq = np.vstack([pad, seq])
    else:
        seq = seq[-_SEQ_LEN:]

    vit_flat = seq.flatten()
    static   = np.array(
        [age, genetic_risk] + [1.0 if t == treatment else 0.0 for t in TREATMENTS],
        dtype=np.float32,
    )
    return np.hstack([vit_flat, static])


# ---------------------------------------------------------------------------
# Importance Aggregation
# ---------------------------------------------------------------------------

def _aggregate_vital_importances(shap_values: np.ndarray) -> dict[str, float]:
    """Absolute importance per vital (sum of abs SHAP across 12 timesteps)."""
    vit_shap = shap_values[: _SEQ_LEN * _NUM_VITALS].reshape(_SEQ_LEN, _NUM_VITALS)
    return {vital: float(np.abs(vit_shap[:, i]).sum()) for i, vital in enumerate(VITALS)}


def _get_vital_signed_shap(shap_values: np.ndarray) -> dict[str, float]:
    """Mean signed SHAP per vital — used to determine direction."""
    vit_shap = shap_values[: _SEQ_LEN * _NUM_VITALS].reshape(_SEQ_LEN, _NUM_VITALS)
    return {vital: float(vit_shap[:, i].mean()) for i, vital in enumerate(VITALS)}


def _get_static_importances(shap_values: np.ndarray) -> dict[str, float]:
    offset = _SEQ_LEN * _NUM_VITALS
    return {
        "age":          abs(float(shap_values[offset])),
        "genetic_risk": abs(float(shap_values[offset + 1])),
    }


def _get_static_signed_shap(shap_values: np.ndarray) -> dict[str, float]:
    offset = _SEQ_LEN * _NUM_VITALS
    return {
        "age":          float(shap_values[offset]),
        "genetic_risk": float(shap_values[offset + 1]),
    }


def _get_feature_direction(signed_shap: float) -> str:
    _NEUTRAL = 1e-4
    if abs(signed_shap) < _NEUTRAL:
        return "neutral"
    return "increases_risk" if signed_shap > 0 else "decreases_risk"


def _get_plain_english(feature: str, direction: str) -> str:
    if direction == "increases_risk":
        return _HIGH_VALUE_INCREASES_RISK.get(feature, "This feature is contributing to elevated sepsis risk.")
    elif direction == "decreases_risk":
        return _LOW_VALUE_DECREASES_RISK.get(feature, "This feature is contributing to reduced sepsis risk.")
    return "This feature has minimal effect on the current sepsis risk assessment."


def _build_plain_english_summary(
    top_features: list[dict],
    treatment:    str,
    genetic_risk: float,
) -> str:
    parts = [
        f"{TREATMENT_NAMES.get(treatment, treatment)} was recommended "
        "based on the following analysis of this patient's ICU profile:"
    ]
    for i, feat in enumerate(top_features[:3], start=1):
        parts.append(
            f"{i}. {feat['feature'].replace('_', ' ').title()} "
            f"(importance {feat['importance']:.2f}) — "
            f"{feat['plain_english']}"
        )
    if genetic_risk > 0.6:
        parts.append(
            f"Note: This patient's high SOFA severity score ({genetic_risk:.2f}) "
            "indicates significant multi-organ dysfunction. "
            "Vasopressor therapy and early broad-spectrum antibiotics are "
            "prioritised for this severity profile."
        )
    elif genetic_risk > 0.3:
        parts.append(
            f"This patient's moderate SOFA severity score ({genetic_risk:.2f}) "
            "suggests partial organ dysfunction. "
            "Antibiotic therapy with close haemodynamic monitoring is recommended."
        )
    else:
        parts.append(
            f"This patient's low SOFA severity score ({genetic_risk:.2f}) "
            "indicates preserved organ function. "
            "Early antibiotic therapy with IV fluid resuscitation is preferred."
        )
    return " ".join(parts)


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def explain_recommendation(
    patient_vitals: list[dict],
    age:            float,
    genetic_risk:   float,
    treatment:      str,
) -> dict:
    """
    Generate SHAP-based explanation for a sepsis treatment recommendation.

    Returns:
        Dict with: recommended_treatment, top_factors, genetic_impact_summary,
                   plain_english_summary
    """
    _load_explainer_artifacts()

    X       = _build_flat_feature_vector(patient_vitals, age, genetic_risk, treatment)
    X_2d    = X.reshape(1, -1)

    logger.info(
        "Computing SHAP for treatment=%s age=%.0f sofa_proxy=%.2f",
        treatment, age, genetic_risk,
    )

    shap_vals = _explainer.shap_values(X_2d, nsamples=50)[0]

    vital_imp     = _aggregate_vital_importances(shap_vals)
    vital_signed  = _get_vital_signed_shap(shap_vals)
    static_imp    = _get_static_importances(shap_vals)
    static_signed = _get_static_signed_shap(shap_vals)

    all_features: list[dict] = []

    for vital, imp in vital_imp.items():
        direction = _get_feature_direction(vital_signed[vital])
        all_features.append({
            "feature":       vital,
            "importance":    round(imp, 4),
            "direction":     direction,
            "plain_english": _get_plain_english(vital, direction),
        })

    for feat, imp in static_imp.items():
        direction = _get_feature_direction(static_signed[feat])
        all_features.append({
            "feature":       feat,
            "importance":    round(imp, 4),
            "direction":     direction,
            "plain_english": _get_plain_english(feat, direction),
        })

    top_factors = sorted(all_features, key=lambda x: x["importance"], reverse=True)[:3]

    # SOFA severity summary
    if genetic_risk > 0.7:
        sofa_summary = (
            f"High SOFA severity proxy ({genetic_risk:.2f}) indicates significant "
            "multi-organ dysfunction. Aggressive early intervention — broad-spectrum "
            "antibiotics within 1 hour and vasopressor support if MAP < 65 — is "
            "indicated. Survival benefit is strongly time-dependent at this severity."
        )
    elif genetic_risk > 0.4:
        sofa_summary = (
            f"Moderate SOFA severity proxy ({genetic_risk:.2f}) indicates partial "
            "organ dysfunction. IV fluid resuscitation (30 ml/kg) and antibiotic "
            "therapy are recommended. Reassess haemodynamic response at 3 hours."
        )
    else:
        sofa_summary = (
            f"Low SOFA severity proxy ({genetic_risk:.2f}) suggests preserved organ "
            "function. Early antibiotic therapy is indicated. Fluid resuscitation "
            "and close monitoring are recommended. Vasopressors likely not required."
        )

    return {
        "recommended_treatment":  treatment,
        "top_factors":            top_factors,
        "genetic_impact_summary": sofa_summary,
        "plain_english_summary":  _build_plain_english_summary(top_factors, treatment, genetic_risk),
    }
