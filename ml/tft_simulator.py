"""
ml/tft_simulator.py
====================
TFT inference engine — mirrors ml/simulator.py for the LSTM but uses
the TFT model and also returns interpretable attention + VSN weights.

Key additions over the LSTM simulator:
  - attention_maps:  (n_heads, timesteps, timesteps) showing which
                     past timesteps the model focused on
  - vsn_weights:     (timesteps, num_vitals) showing which vital
                     mattered most at each step
  - Both are averaged across MC Dropout samples for stable estimates

Usage:
    from ml.tft_simulator import simulate_tft, get_tft_attention

    result = simulate_tft(patient_vitals, age, genetic_risk, "antibiotics")
    attention = get_tft_attention(patient_vitals, age, genetic_risk)
"""

from __future__ import annotations

import logging
import pickle
from pathlib import Path
from typing import Any

import numpy as np

from ml.treatment_config import TREATMENTS, validate_treatment

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------------

BASE_DIR           = Path(__file__).resolve().parent.parent
TFT_MODEL_PATH     = BASE_DIR / "models" / "tft_model.keras"
TFT_SCALER_PATH    = BASE_DIR / "models" / "tft_scalers.pkl"
TFT_THRESHOLD_PATH = BASE_DIR / "models" / "tft_threshold.pkl"

# ---------------------------------------------------------------------------
# Constants (must match train_tft.py and train.py)
# ---------------------------------------------------------------------------

_SEQ_LEN    = 12
_NUM_VITALS = 4
_MC_SAMPLES = 30     # MC Dropout forward passes
_FUTURE     = 6      # projection steps
VITALS      = ["blood_pressure", "glucose", "heart_rate", "inflammation"]

# ---------------------------------------------------------------------------
# Lazy-loaded state
# ---------------------------------------------------------------------------

_tft_model:     Any | None = None
_tft_interp:    Any | None = None   # interpretability model
_tft_scalers:   dict | None = None
_tft_threshold: float       = 0.3
_class_prior:   float       = 0.1


def _load_tft() -> None:
    """Lazy-load TFT model + scalers on first call."""
    global _tft_model, _tft_interp, _tft_scalers, _tft_threshold, _class_prior

    if _tft_model is not None:
        return

    for path, label in [
        (TFT_MODEL_PATH,  "TFT model (run: python -m ml.train_tft)"),
        (TFT_SCALER_PATH, "TFT scalers (run: python -m ml.train_tft)"),
    ]:
        if not path.exists():
            raise RuntimeError(f"{label} not found at {path}.")

    import tensorflow as tf
    from ml.tft import get_attention_model

    logger.info("Loading TFT model (first call)...")
    _tft_model  = tf.keras.models.load_model(
        TFT_MODEL_PATH,
        compile=False,
    )
    _tft_interp = get_attention_model(_tft_model)

    with open(TFT_SCALER_PATH, "rb") as f:
        _tft_scalers = pickle.load(f)

    if TFT_THRESHOLD_PATH.exists():
        with open(TFT_THRESHOLD_PATH, "rb") as f:
            _tft_threshold = pickle.load(f).get("threshold", 0.3)

    # Estimate class prior from SHAP background if available
    bg_path = BASE_DIR / "models" / "tft_background.pkl"
    if bg_path.exists():
        with open(bg_path, "rb") as f:
            bg = pickle.load(f)
        # last 4 static cols are treatment one-hots; col -5 is genetic_risk
        _class_prior = min(0.4, max(0.05, float(bg[:, -5].mean())))

    logger.info(
        "TFT loaded — threshold=%.3f  class_prior=%.3f",
        _tft_threshold, _class_prior,
    )


# ---------------------------------------------------------------------------
# Core helpers
# ---------------------------------------------------------------------------

def _prepare_inputs(
    vitals: list[dict], age: float, genetic_risk: float, treatment: str,
) -> tuple[np.ndarray, np.ndarray]:
    """Build scaled (vitals_seq, static_vec) ready for TFT inference."""
    _load_tft()
    assert _tft_scalers is not None

    seq = np.array([[v[vital] for vital in VITALS] for v in vitals],
                   dtype=np.float32)
    if len(seq) < _SEQ_LEN:
        pad = np.zeros((_SEQ_LEN - len(seq), _NUM_VITALS), dtype=np.float32)
        seq = np.vstack([pad, seq])
    else:
        seq = seq[-_SEQ_LEN:]

    vit_sc = _tft_scalers["vit_scaler"]
    sta_sc = _tft_scalers["sta_scaler"]

    vit_scaled = vit_sc.transform(seq).reshape(1, _SEQ_LEN, _NUM_VITALS)
    static_raw = np.array(
        [age, genetic_risk] + [1.0 if t == treatment else 0.0 for t in TREATMENTS],
        dtype=np.float32,
    ).reshape(1, -1)
    sta_scaled = sta_sc.transform(static_raw)

    return vit_scaled, sta_scaled


def _calibrate_risk(raw_risk: float) -> float:
    """Platt-style calibration using class prior."""
    eps  = 1e-7
    log  = np.log(raw_risk + eps) - np.log(1 - raw_risk + eps)
    adj  = log + np.log(_class_prior + eps) - np.log(1 - _class_prior + eps)
    return float(1.0 / (1.0 + np.exp(-adj)))


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def simulate_tft(
    patient_vitals: list[dict],
    age:            float,
    genetic_risk:   float,
    treatment:      str,
    future_steps:   int = _FUTURE,
) -> dict:
    """
    Autoregressive TFT simulation with MC Dropout uncertainty.

    Returns same schema as ml.simulator.simulate_treatment so
    existing routes work unchanged.
    """
    _load_tft()
    assert _tft_model is not None
    assert _tft_scalers is not None

    validate_treatment(treatment)
    yvit_sc = _tft_scalers["y_vit_scaler"]

    live_vitals   = list(patient_vitals)
    projected     = []

    for step in range(future_steps):
        vit_sc_in, sta_sc_in = _prepare_inputs(
            live_vitals, age, genetic_risk, treatment,
        )
        # Stack _MC_SAMPLES copies for batched MC Dropout
        vit_batch = np.repeat(vit_sc_in, _MC_SAMPLES, axis=0)
        sta_batch = np.repeat(sta_sc_in, _MC_SAMPLES, axis=0)

        preds = _tft_model.predict(
            {"vitals_input": vit_batch, "static_input": sta_batch},
            verbose=0,
        )
        pred_vit_sc  = preds[0]   # (MC, 4)
        pred_risk_raw = preds[1].flatten()  # (MC,)

        # Inverse-transform vitals
        pred_vit = yvit_sc.inverse_transform(pred_vit_sc)  # (MC, 4)
        mean_vit = pred_vit.mean(axis=0)
        std_vit  = pred_vit.std(axis=0)

        # Risk stats
        mean_risk_raw = float(pred_risk_raw.mean())
        std_risk      = float(pred_risk_raw.std())
        mean_risk     = _calibrate_risk(mean_risk_raw)

        next_vital = {v: round(float(mean_vit[i]), 2)
                      for i, v in enumerate(VITALS)}
        next_vital["timestep"] = len(live_vitals)

        projected.append({
            **next_vital,
            "predicted_risk":   round(mean_risk, 4),
            "risk_uncertainty": round(std_risk,  4),
            "risk_level":       ("High"   if mean_risk > _tft_threshold * 1.3 else
                                 "Medium" if mean_risk > _tft_threshold * 0.6 else "Low"),
            "vital_std":        {v: round(float(std_vit[i]), 3) for i, v in enumerate(VITALS)},
        })

        live_vitals.append(next_vital)

    risks = [p["predicted_risk"] for p in projected]
    final_risk = round(np.mean(risks), 4)

    baseline_vit, baseline_sta = _prepare_inputs(
        patient_vitals, age, genetic_risk, "no_intervention",
    )
    bl_preds = _tft_model.predict(
        {"vitals_input": np.repeat(baseline_vit, _MC_SAMPLES, axis=0),
         "static_input": np.repeat(baseline_sta, _MC_SAMPLES, axis=0)},
        verbose=0,
    )
    baseline_risk = _calibrate_risk(float(bl_preds[1].mean()))

    improvement    = round(max(0.0, baseline_risk - final_risk), 4)
    threshold_flag = final_risk >= _tft_threshold

    return {
        "treatment":       treatment,
        "model":           "TFT_v1",
        "projected_vitals": projected,
        "final_risk_score": final_risk,
        "baseline_risk":   round(baseline_risk, 4),
        "improvement":     improvement,
        "threshold":       round(_tft_threshold, 4),
        "high_risk":       threshold_flag,
        "confidence_level": (
            "High" if all(p["risk_uncertainty"] < 0.08 for p in projected)
            else "Medium" if all(p["risk_uncertainty"] < 0.15 for p in projected)
            else "Low"
        ),
    }


def get_tft_attention(
    patient_vitals: list[dict],
    age:            float,
    genetic_risk:   float,
    treatment:      str = "no_intervention",
    n_samples:      int = 5,
) -> dict:
    """
    Extract interpretable attention weights and VSN weights from the TFT.

    Returns:
        attention_maps:    averaged (n_heads, T, T) attention matrix
        vsn_weights:       averaged (T, num_vitals) variable selection
        attention_summary: plain-English focus description
        top_vital:         which vital the model focused on most
        critical_timestep: which past timestep was most attended to
    """
    _load_tft()
    if _tft_interp is None:
        raise RuntimeError("Interpretability model not available.")

    vit_sc_in, sta_sc_in = _prepare_inputs(
        patient_vitals, age, genetic_risk, treatment,
    )
    vit_batch = np.repeat(vit_sc_in, n_samples, axis=0)
    sta_batch = np.repeat(sta_sc_in, n_samples, axis=0)

    outputs = _tft_interp.predict(
        {"vitals_input": vit_batch, "static_input": sta_batch},
        verbose=0,
    )

    # Depending on interpretability model structure
    if len(outputs) >= 4:
        attn_weights = outputs[2]   # (n_samples, n_heads, T, T)
        vsn_weights  = outputs[3]   # (n_samples, T, num_vitals)
    else:
        # Fallback: uniform weights
        T = _SEQ_LEN
        attn_weights = np.ones((n_samples, 4, T, T)) / T
        vsn_weights  = np.ones((n_samples, T, _NUM_VITALS)) / _NUM_VITALS

    # Average across MC samples
    mean_attn = attn_weights.mean(axis=0)  # (n_heads, T, T)
    mean_vsn  = vsn_weights.mean(axis=0)   # (T, num_vitals)

    # Summarise: which timestep received most attention (averaged over heads)
    mean_attn_per_step = mean_attn.mean(axis=0).mean(axis=0)  # (T,)
    critical_t = int(np.argmax(mean_attn_per_step))

    # Which vital was most selected (averaged over time)
    vital_importance = mean_vsn.mean(axis=0)  # (num_vitals,)
    top_vital_idx    = int(np.argmax(vital_importance))
    vital_names = ["Blood Pressure", "Glucose", "Heart Rate", "Inflammation (WBC)"]

    return {
        "model":            "TFT_v1",
        "attention_maps":   mean_attn.tolist(),   # (n_heads, T, T) — for heatmap
        "vsn_weights":      mean_vsn.tolist(),     # (T, num_vitals) — for bar chart
        "vital_importance": {
            vital_names[i]: round(float(vital_importance[i]), 4)
            for i in range(_NUM_VITALS)
        },
        "top_vital":           vital_names[top_vital_idx],
        "critical_timestep":   critical_t,
        "attention_summary": (
            f"The TFT model was most focused on timestep {critical_t} of the "
            f"patient's vital history, paying closest attention to "
            f"{vital_names[top_vital_idx]} as the primary driver of its assessment."
        ),
    }
