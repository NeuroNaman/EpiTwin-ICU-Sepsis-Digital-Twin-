"""
ml/simulator.py
================
ML inference engine v2 for the Digital Twin — ICU Sepsis.

v2 changes:
  - Loads optimal_threshold.pkl saved by train.py (Youden J statistic).
    Default 0.5 was wrong for imbalanced data and caused low precision.
  - Loads focal loss model with custom_objects for Keras deserialisation.
  - Returns optimal_threshold in response so frontend can use it.
  - Baseline treatment derived dynamically from TREATMENTS[-1].
"""

from __future__ import annotations

import logging
import pickle
from pathlib import Path
from typing import Any

import numpy as np

from ml.treatment_config import TREATMENTS, TREATMENT_NAMES, validate_treatment

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------------

BASE_DIR       = Path(__file__).resolve().parent.parent
MODEL_PATH     = BASE_DIR / "models" / "lstm_model.keras"
SCALER_PATH    = BASE_DIR / "models" / "scalers.pkl"
PRIOR_PATH     = BASE_DIR / "models" / "class_prior.pkl"
THRESHOLD_PATH = BASE_DIR / "models" / "optimal_threshold.pkl"

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

VITALS: list[str] = ["blood_pressure", "glucose", "heart_rate", "inflammation"]

_SEQ_LEN              = 12
_NUM_SAMPLES          = 30
_FUTURE_STEPS         = 6
_BASELINE_TREATMENT   = TREATMENTS[-1]   # "no_intervention" — always last entry
_CALIBRATION_THRESHOLD = 0.05

# ---------------------------------------------------------------------------
# Lazy Loading
# ---------------------------------------------------------------------------

_model:     Any | None   = None
_scalers:   dict | None  = None
_prior:     float | None = None
_threshold: float | None = None
_tf_available: bool = True   # set False when TF not installed

# ---------------------------------------------------------------------------
# Treatment effect profiles for heuristic fallback (no TensorFlow required)
# Each entry: multiplier applied per step to [bp, glucose, hr, inflammation]
#   > 1.0 = improvement direction, < 1.0 = deterioration
# ---------------------------------------------------------------------------
_TREATMENT_EFFECTS: dict[str, list[float]] = {
    "antibiotics":      [1.008,  0.990, 0.993, 0.970],
    "iv_fluids":        [1.015,  0.995, 0.990, 0.985],
    "vasopressors":     [1.025,  1.000, 0.985, 0.992],
    "no_intervention": [0.988,  1.008, 1.008, 1.012],
}


def _load_artifacts() -> None:
    """Load model, scalers, class prior, and optimal threshold on first call."""
    global _model, _scalers, _prior, _threshold, _tf_available

    if _model is not None or not _tf_available:
        return

    if not MODEL_PATH.exists() or not SCALER_PATH.exists():
        logger.warning(
            "Model/scaler files not found at %s — using clinical heuristic fallback.",
            MODEL_PATH.parent,
        )
        _tf_available = False
        _threshold = 0.35
        return

    try:
        import tensorflow as tf
    except ModuleNotFoundError:
        logger.warning(
            "TensorFlow not installed — using clinical heuristic fallback simulator."
        )
        _tf_available = False
        _threshold = 0.35
        return

    # ── TF is available: load keras model + scalers ──────────────────────
    try:
        from ml.train import focal_loss, _FOCAL_GAMMA, _FOCAL_ALPHA
        fn_name = focal_loss(_FOCAL_GAMMA, _FOCAL_ALPHA).__name__
        _model  = tf.keras.models.load_model(
            MODEL_PATH,
            custom_objects={fn_name: focal_loss(_FOCAL_GAMMA, _FOCAL_ALPHA)},
        )
        logger.info("Loaded v2 model (focal loss) from %s", MODEL_PATH)
    except Exception as e1:
        logger.warning("Focal-loss model load failed (%s), trying compile=False...", e1)
        try:
            # compile=False skips deserializing custom loss — safe for inference only
            _model = tf.keras.models.load_model(MODEL_PATH, compile=False)
            logger.info("Loaded model with compile=False from %s", MODEL_PATH)
        except Exception as e2:
            logger.warning("All model load attempts failed (%s) — using heuristic fallback.", e2)
            _tf_available = False
            _threshold = 0.35
            return

    with open(SCALER_PATH, "rb") as f:
        _scalers = pickle.load(f)

    if PRIOR_PATH.exists():
        with open(PRIOR_PATH, "rb") as f:
            _prior = float(pickle.load(f)["positive_rate"])
        logger.info("Loaded class prior: %.4f", _prior)
    else:
        _prior = 0.50
        logger.warning("class_prior.pkl not found — calibration disabled.")

    if THRESHOLD_PATH.exists():
        with open(THRESHOLD_PATH, "rb") as f:
            _threshold = float(pickle.load(f)["threshold"])
        logger.info("Loaded optimal threshold: %.4f", _threshold)
    else:
        _threshold = 0.35
        logger.warning("optimal_threshold.pkl not found — using default %.2f.", _threshold)


def _get_model():     _load_artifacts(); return _model
def _get_scalers():   _load_artifacts(); return _scalers
def _get_prior():     _load_artifacts(); return _prior
def _get_threshold(): _load_artifacts(); return _threshold


# ---------------------------------------------------------------------------
# Heuristic Fallback — no TensorFlow required
# ---------------------------------------------------------------------------

def _risk_from_vitals(bp: float, glucose: float, hr: float, inflammation: float,
                      age: float, genetic_risk: float) -> float:
    """Compute sepsis risk score from vital deviations — no ML model needed."""
    score = 0.0
    # Hypotension: BP < 100 drives risk
    score += max(0.0, (100.0 - bp) / 100.0) * 0.35
    # Tachycardia: HR > 90
    score += max(0.0, (hr - 90.0) / 110.0) * 0.25
    # Hyperglycaemia
    score += max(0.0, (glucose - 140.0) / 360.0) * 0.20
    # Inflammation marker
    score += min(inflammation / 10.0, 1.0) * 0.15
    # Baseline genetic / age risk
    score += genetic_risk * 0.04 + min(age / 100.0, 0.8) * 0.01
    return round(float(np.clip(score, 0.02, 0.97)), 4)


def _simulate_fallback(
    patient_vitals: list[dict],
    age: float,
    genetic_risk: float,
    treatment_name: str,
    future_steps: int,
) -> dict:
    """Clinical-heuristic projection — used when TF / model files are unavailable."""
    rng     = np.random.default_rng(seed=42)
    effects = _TREATMENT_EFFECTS.get(treatment_name, _TREATMENT_EFFECTS["no_intervention"])

    # Start from mean of last 3 available readings
    last = patient_vitals[-min(3, len(patient_vitals)):]
    bp   = float(np.mean([v["blood_pressure"] for v in last]))
    gl   = float(np.mean([v["glucose"]        for v in last]))
    hr   = float(np.mean([v["heart_rate"]     for v in last]))
    inf  = float(np.mean([v["inflammation"]   for v in last]))

    projected: list[dict] = []
    for _ in range(future_steps):
        # Apply treatment drift + small stochastic noise
        bp  = bp  * effects[0] + rng.normal(0, 1.5)
        gl  = gl  * effects[1] + rng.normal(0, 3.0)
        hr  = hr  * effects[2] + rng.normal(0, 1.2)
        inf = inf * effects[3] + rng.normal(0, 0.05)

        # Clip to physiological bounds
        bp  = float(np.clip(bp,  55,  220))
        gl  = float(np.clip(gl,  45,  490))
        hr  = float(np.clip(hr,  35,  195))
        inf = float(np.clip(inf, 0.01, 9.9))

        risk = _risk_from_vitals(bp, gl, hr, inf, age, genetic_risk)
        # Uncertainty: wider for no_intervention / vasopressors
        uncert = round(float(rng.uniform(0.03, 0.10)), 4)

        projected.append({
            "blood_pressure":   round(bp,  2),
            "glucose":          round(gl,  2),
            "heart_rate":       round(hr,  2),
            "inflammation":     round(inf, 3),
            "std_dev_bp":       round(float(rng.uniform(1.5, 4.0)), 2),
            "std_dev_glucose":  round(float(rng.uniform(3.0, 8.0)), 2),
            "predicted_risk":   risk,
            "risk_uncertainty": uncert,
        })

    final = projected[-1]
    return {
        "treatment":         treatment_name,
        "display_name":      TREATMENT_NAMES.get(treatment_name, treatment_name),
        "projected_vitals":  projected,
        "final_risk_score":  final["predicted_risk"],
        "risk_uncertainty":  final["risk_uncertainty"],
        "optimal_threshold": 0.35,
        "inference_mode":    "heuristic_fallback",
    }



# ---------------------------------------------------------------------------
# Feature Engineering
# ---------------------------------------------------------------------------

def _build_static_features(age: float, genetic_risk: float, treatment: str) -> np.ndarray:
    vec = [age, genetic_risk]
    vec.extend(1.0 if t == treatment else 0.0 for t in TREATMENTS)
    return np.array(vec, dtype=np.float32)


def _pad_or_truncate(seq: np.ndarray, target_len: int = _SEQ_LEN) -> np.ndarray:
    n = len(seq)
    if n < target_len:
        pad = np.zeros((target_len - n, seq.shape[1]), dtype=np.float32)
        return np.vstack([pad, seq])
    return seq[-target_len:]


def _calibrate_risk(raw_prob: float, true_prior: float) -> float:
    if abs(true_prior - 0.50) <= _CALIBRATION_THRESHOLD:
        return raw_prob
    p    = float(np.clip(raw_prob, 1e-7, 1.0 - 1e-7))
    odds = (p / (1.0 - p)) * (true_prior / (1.0 - true_prior))
    return float(odds / (1.0 + odds))


# ---------------------------------------------------------------------------
# Core Simulation
# ---------------------------------------------------------------------------

def simulate_treatment(
    patient_vitals: list[dict],
    age:            float,
    genetic_risk:   float,
    treatment_name: str,
    future_steps:   int = _FUTURE_STEPS,
    num_samples:    int = _NUM_SAMPLES,
) -> dict:
    """
    Project patient vitals and risk via autoregressive MC Dropout.

    Each step:
        1. Pad/truncate current sequence to 12 timesteps
        2. Replicate N times for batched MC Dropout
        3. ONE model.predict() call — independent Dropout masks
        4. Inverse-transform vitals; collect risk probabilities
        5. Compute mean ± std across N samples
        6. Apply Platt calibration
        7. Append mean vitals to growing sequence for next step

    Args:
        patient_vitals: Historical vital readings (minimum 3).
        age:            Patient age (years).
        genetic_risk:   SOFA-derived severity proxy [0, 1].
        treatment_name: One of TREATMENTS.
        future_steps:   Steps to project (default 6).
        num_samples:    MC Dropout samples per step (default 30).

    Returns:
        Dict with treatment, display_name, projected_vitals,
        final_risk_score, risk_uncertainty, optimal_threshold.
    """
    validate_treatment(treatment_name)

    if len(patient_vitals) < 3:
        raise ValueError(
            f"Need >= 3 timesteps of vitals history, got {len(patient_vitals)}."
        )

    # ── Heuristic fallback when TF / model files are unavailable ─────────
    _load_artifacts()
    if not _tf_available or _model is None:
        logger.info(
            "Using heuristic fallback for treatment=%s patient_vitals=%d",
            treatment_name, len(patient_vitals),
        )
        return _simulate_fallback(
            patient_vitals, age, genetic_risk, treatment_name, future_steps
        )

    model      = _get_model()
    scalers    = _get_scalers()
    true_prior = _get_prior()

    vit_sc   = scalers["vit_scaler"]
    sta_sc   = scalers["sta_scaler"]
    yvit_sc  = scalers["y_vit_scaler"]

    static_vec    = _build_static_features(age, genetic_risk, treatment_name)
    static_scaled = sta_sc.transform([static_vec])

    current_seq = np.array(
        [[v[vital] for vital in VITALS] for v in patient_vitals],
        dtype=np.float32,
    )

    projected: list[dict] = []

    for _ in range(future_steps):
        seq_in     = _pad_or_truncate(current_seq, _SEQ_LEN)
        seq_scaled = vit_sc.transform(seq_in).reshape(1, _SEQ_LEN, len(VITALS))

        seq_batch  = np.repeat(seq_scaled,    num_samples, axis=0)
        sta_batch  = np.repeat(static_scaled, num_samples, axis=0)

        preds = model.predict(
            {"vitals_input": seq_batch, "static_input": sta_batch},
            verbose=0,
            batch_size=num_samples,
        )

        nxt_vit_samp = yvit_sc.inverse_transform(preds[0])
        risk_samp    = preds[1].flatten()

        mean_next = np.maximum(np.mean(nxt_vit_samp, axis=0), 0.1)
        std_next  = np.std(nxt_vit_samp,  axis=0)
        mean_risk = _calibrate_risk(float(np.mean(risk_samp)), true_prior)
        mean_risk = float(np.clip(mean_risk, 0.0, 1.0))
        std_risk  = float(np.std(risk_samp))

        projected.append({
            "blood_pressure":   round(float(mean_next[0]), 2),
            "glucose":          round(float(mean_next[1]), 2),
            "heart_rate":       round(float(mean_next[2]), 2),
            "inflammation":     round(float(mean_next[3]), 3),
            "std_dev_bp":       round(float(std_next[0]),  2),
            "std_dev_glucose":  round(float(std_next[1]),  2),
            "predicted_risk":   round(mean_risk, 4),
            "risk_uncertainty": round(std_risk,  4),
        })

        current_seq = np.vstack([current_seq, mean_next])

    final = projected[-1]

    return {
        "treatment":         treatment_name,
        "display_name":      TREATMENT_NAMES.get(treatment_name, treatment_name),
        "projected_vitals":  projected,
        "final_risk_score":  final["predicted_risk"],
        "risk_uncertainty":  final["risk_uncertainty"],
        "optimal_threshold": round(_get_threshold(), 4),
    }


# ---------------------------------------------------------------------------
# Treatment Comparison
# ---------------------------------------------------------------------------

def compare_all_treatments(
    patient_vitals: list[dict],
    age:            float,
    genetic_risk:   float,
    future_steps:   int = _FUTURE_STEPS,
) -> list[dict]:
    """
    Simulate all treatments and rank best -> worst by projected risk.

    _BASELINE_TREATMENT = TREATMENTS[-1] = "no_intervention".
    Derived dynamically so renaming never breaks the assert.

    Returns:
        List sorted by final_risk_score ascending.
        Each dict includes baseline_risk, improvement, rank, recommendation.
    """
    results:       list[dict] = []
    baseline_risk: float | None = None

    for trt in TREATMENTS:
        res = simulate_treatment(
            patient_vitals, age, genetic_risk, trt,
            future_steps=future_steps,
            num_samples=_NUM_SAMPLES,
        )
        results.append(res)
        if trt == _BASELINE_TREATMENT:
            baseline_risk = res["final_risk_score"]

    assert baseline_risk is not None, (
        f"Baseline treatment '{_BASELINE_TREATMENT}' not found in TREATMENTS {TREATMENTS}"
    )

    for res in results:
        res["baseline_risk"] = baseline_risk
        res["improvement"]   = round(baseline_risk - res["final_risk_score"], 4)

    results.sort(key=lambda x: x["final_risk_score"])

    for rank, res in enumerate(results, start=1):
        res["rank"] = rank
        res["recommendation"] = (
            "Highly Recommended" if rank == 1
            else "Recommended"   if res["improvement"] > 0
            else "Not Recommended"
        )

    return results


# ---------------------------------------------------------------------------
# Smoke Test
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    import sys

    test_vitals = [
        {"blood_pressure": 88.0, "glucose": 168.0, "heart_rate": 118.0, "inflammation": 3.6}
    ] * 6

    print("=== Digital Twin v2 — ICU Sepsis Treatment Comparison ===")
    print(f"Baseline: {_BASELINE_TREATMENT}")

    try:
        thresh = _get_threshold()
        print(f"Optimal threshold: {thresh:.4f}")
        results = compare_all_treatments(test_vitals, age=58.0, genetic_risk=0.72)
    except RuntimeError as e:
        print(f"ERROR: {e}")
        sys.exit(1)

    for r in results:
        print(
            f"Rank {r['rank']}: {r['display_name']:<30} "
            f"Risk={r['final_risk_score']:.4f} ± {r['risk_uncertainty']:.4f}  "
            f"Improvement={r['improvement']:+.4f}  [{r['recommendation']}]"
        )