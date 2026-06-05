"""
ml/train_tft.py
================
Training pipeline for the Temporal Fusion Transformer Digital Twin.

Reuses data loading from train.py but uses the TFT architecture.
Saves to models/ with a tft_ prefix so both LSTM and TFT can coexist.

Artifacts saved:
    models/tft_model.keras          — best TFT model
    models/tft_scalers.pkl          — StandardScalers for vitals/static/y
    models/tft_threshold.pkl        — Youden J optimal threshold
    models/tft_background.pkl       — SHAP background for TFT

Usage:
    python -m ml.train_tft
    python -m ml.train_tft --data data/patients.csv --epochs 80
"""

from __future__ import annotations

import argparse
import logging
import pickle
import shutil
import traceback
from pathlib import Path

import numpy as np
import tensorflow as tf
from sklearn.metrics import (
    f1_score, mean_squared_error, precision_score,
    recall_score, roc_auc_score, roc_curve,
)
from sklearn.model_selection import KFold
from sklearn.preprocessing import StandardScaler
from sklearn.utils.class_weight import compute_class_weight

from ml.tft import build_tft_model
from ml.train import (
    load_and_prepare_data, find_optimal_threshold, focal_loss,
    weighted_focal_loss,
    _FOCAL_GAMMA, _FOCAL_ALPHA, _N_SPLITS, _EPOCHS, _BATCH_SIZE,
    _PATIENCE, _SEQ_LEN, _NUM_VITALS, _NUM_STATIC, _MIN_AUC,
    _MAX_UPSAMPLE_RATIO, _SHAP_BACKGROUND_SAMPLES,
)

_MAX_SAMPLES = 100_000
_TEST_SIZE    = 0.20

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s  %(levelname)-8s  %(message)s",
    datefmt="%H:%M:%S",
)
logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------------

BASE_DIR              = Path(__file__).resolve().parent.parent
DATA_PATH             = BASE_DIR / "data" / "patients.csv"
MODELS_DIR            = BASE_DIR / "models"
TFT_MODEL_PATH        = MODELS_DIR / "tft_model.keras"
TFT_SCALER_PATH       = MODELS_DIR / "tft_scalers.pkl"
TFT_THRESHOLD_PATH    = MODELS_DIR / "tft_threshold.pkl"
TFT_BACKGROUND_PATH   = MODELS_DIR / "tft_background.pkl"


# ---------------------------------------------------------------------------
# Training Pipeline
# ---------------------------------------------------------------------------

def train_tft(csv_path: Path = DATA_PATH) -> None:
    """
    3-fold CV training for the TFT Digital Twin.
    Uses the same data pipeline, focal loss, and upsampling as the LSTM trainer.
    """
    MODELS_DIR.mkdir(parents=True, exist_ok=True)

    X_vit, X_sta, y_vit, y_risk, pid_per_sample = load_and_prepare_data(csv_path)

    unique_pids   = np.unique(pid_per_sample)
    kf            = KFold(n_splits=_N_SPLITS, shuffle=True, random_state=42)
    fold_metrics  = []
    best_val_auc  = -1.0
    best_fold     = -1
    best_scalers  = None
    best_background = None
    best_threshold  = 0.3

    for fold_idx, (pid_train_idx, pid_test_idx) in enumerate(
        kf.split(unique_pids), start=1
    ):
        logger.info("─── TFT Fold %d / %d ───────────────────────────", fold_idx, _N_SPLITS)

        train_pids = unique_pids[pid_train_idx]
        test_pids  = unique_pids[pid_test_idx]
        tr_mask    = np.isin(pid_per_sample, train_pids)
        te_mask    = np.isin(pid_per_sample, test_pids)

        X_vit_tr, X_vit_te = X_vit[tr_mask], X_vit[te_mask]
        X_sta_tr, X_sta_te = X_sta[tr_mask], X_sta[te_mask]
        y_vit_tr, y_vit_te = y_vit[tr_mask], y_vit[te_mask]
        y_rsk_tr, y_rsk_te = y_risk[tr_mask], y_risk[te_mask]

        n_tr, T, F = X_vit_tr.shape
        n_te       = X_vit_te.shape[0]

        # ── Scaling ──────────────────────────────────────────────────────────
        vit_sc, sta_sc, yvit_sc = StandardScaler(), StandardScaler(), StandardScaler()
        X_vit_tr_sc = vit_sc.fit_transform(X_vit_tr.reshape(-1, F)).reshape(n_tr, T, F)
        X_vit_te_sc = vit_sc.transform(X_vit_te.reshape(-1, F)).reshape(n_te, T, F)
        X_sta_tr_sc = sta_sc.fit_transform(X_sta_tr)
        X_sta_te_sc = sta_sc.transform(X_sta_te)
        y_vit_tr_sc = yvit_sc.fit_transform(y_vit_tr)
        y_vit_te_sc = yvit_sc.transform(y_vit_te)

        # ── Sample Weights ───────────────────────────────────────────────────
        cw     = compute_class_weight("balanced", classes=np.array([0, 1]),
                                      y=y_rsk_tr.flatten().astype(int))
        cw_dict = {0: float(cw[0]), 1: float(cw[1])}
        sw_arr  = np.array([cw_dict[int(y)] for y in y_rsk_tr.flatten()],
                           dtype=np.float32)

        # ── Capped Upsampling ────────────────────────────────────────────────
        pos_idx = np.where(y_rsk_tr.flatten() == 1)[0]
        neg_idx = np.where(y_rsk_tr.flatten() == 0)[0]
        if len(pos_idx) > 0 and len(neg_idx) > len(pos_idx):
            ratio   = min(len(neg_idx) / len(pos_idx), _MAX_UPSAMPLE_RATIO)
            extra   = np.repeat(pos_idx, max(1, int(ratio) - 1))
            bal_idx = np.concatenate([np.arange(len(y_rsk_tr)), extra])
            np.random.shuffle(bal_idx)
            X_vit_tr_sc = X_vit_tr_sc[bal_idx]
            X_sta_tr_sc = X_sta_tr_sc[bal_idx]
            y_vit_tr_sc = y_vit_tr_sc[bal_idx]
            y_rsk_tr    = y_rsk_tr[bal_idx]
            sw_arr      = sw_arr[bal_idx]


        # ── Cap per fold ──────────────────────────────────────────────────────
        if len(X_vit_tr_sc) > _MAX_SAMPLES:
            rng  = np.random.default_rng(42)
            ridx = rng.choice(len(X_vit_tr_sc), _MAX_SAMPLES, replace=False)
            X_vit_tr_sc = X_vit_tr_sc[ridx]
            X_sta_tr_sc = X_sta_tr_sc[ridx]
            y_vit_tr_sc = y_vit_tr_sc[ridx]
            y_rsk_tr    = y_rsk_tr[ridx]
            sw_arr      = sw_arr[ridx]
            logger.info("TFT fold capped to %d samples", _MAX_SAMPLES)
        # ── Build TFT ────────────────────────────────────────────────────────
        model = build_tft_model(
            timesteps=_SEQ_LEN, num_vitals=_NUM_VITALS, num_static=_NUM_STATIC,
        )
        # Re-compile with focal loss
        model.compile(
            optimizer=tf.keras.optimizers.Adam(learning_rate=3e-4, clipnorm=1.0),
            loss={
                "next_vitals":  "mse",
                "outcome_risk": weighted_focal_loss(_FOCAL_GAMMA, _FOCAL_ALPHA, float(cw[1]), float(cw[0])),
            },
            loss_weights={"next_vitals": 1.0, "outcome_risk": 3.0},
            metrics={
                "outcome_risk": [
                    "accuracy",
                    tf.keras.metrics.AUC(name="auc", num_thresholds=200),
                    tf.keras.metrics.Precision(name="precision", thresholds=0.3),
                    tf.keras.metrics.Recall(name="recall",    thresholds=0.3),
                ],
            },
        )

        fold_path = MODELS_DIR / f"tft_fold{fold_idx}.keras"
        callbacks = [
            tf.keras.callbacks.EarlyStopping(
                monitor="val_outcome_risk_auc", patience=_PATIENCE,
                restore_best_weights=True, mode="max", verbose=1,
            ),
            tf.keras.callbacks.ModelCheckpoint(
                filepath=fold_path, monitor="val_outcome_risk_auc",
                save_best_only=True, mode="max", verbose=0,
            ),
            tf.keras.callbacks.ReduceLROnPlateau(
                monitor="val_outcome_risk_auc", factor=0.5, patience=4,
                min_lr=1e-6, mode="max", verbose=1,
            ),
        ]

        # ── Train ────────────────────────────────────────────────────────────
        model.fit(
            {"vitals_input": X_vit_tr_sc, "static_input": X_sta_tr_sc},
            {"next_vitals":  y_vit_tr_sc, "outcome_risk": y_rsk_tr},
            validation_data=(
                {"vitals_input": X_vit_te_sc, "static_input": X_sta_te_sc},
                {"next_vitals":  y_vit_te_sc, "outcome_risk": y_rsk_te},
            ),
            epochs=_EPOCHS,
            batch_size=_BATCH_SIZE,
            callbacks=callbacks,
            # no sample_weight — class weights baked into weighted_focal_loss
            verbose=1,
        )
        model.save(fold_path)

        # ── Evaluate ─────────────────────────────────────────────────────────
        preds       = model.predict(
            {"vitals_input": X_vit_te_sc, "static_input": X_sta_te_sc}, verbose=0
        )
        pred_vitals = yvit_sc.inverse_transform(preds[0])
        pred_risk   = preds[1].flatten()

        mse = float(mean_squared_error(y_vit_te, pred_vitals))
        try:
            auc = float(roc_auc_score(y_rsk_te.flatten(), pred_risk))
        except ValueError:
            auc = 0.5

        fold_threshold = find_optimal_threshold(y_rsk_te.flatten(), pred_risk)
        pred_class = (pred_risk >= fold_threshold).astype(int)
        prec = float(precision_score(y_rsk_te.flatten(), pred_class, zero_division=0))
        rec  = float(recall_score(y_rsk_te.flatten(),   pred_class, zero_division=0))
        f1   = float(f1_score(y_rsk_te.flatten(),       pred_class, zero_division=0))
        fold_val_auc = float(callbacks[0].best)

        logger.info(
            "TFT Fold %d — MSE:%.4f AUC:%.4f Prec:%.4f Rec:%.4f F1:%.4f Thresh:%.3f",
            fold_idx, mse, auc, prec, rec, f1, fold_threshold,
        )
        fold_metrics.append((mse, auc, prec, rec, f1))

        if fold_val_auc > best_val_auc:
            best_val_auc   = fold_val_auc
            best_fold      = fold_idx
            best_threshold = fold_threshold
            best_scalers   = {"vit_scaler": vit_sc, "sta_scaler": sta_sc,
                              "y_vit_scaler": yvit_sc}
            n_bg   = min(_SHAP_BACKGROUND_SAMPLES, len(X_vit_te_sc))
            bg_idx = np.random.choice(len(X_vit_te_sc), n_bg, replace=False)
            best_background = np.hstack([
                X_vit_te_sc[bg_idx].reshape(n_bg, -1), X_sta_te_sc[bg_idx],
            ])
            shutil.copy(fold_path, TFT_MODEL_PATH)
            logger.info("TFT best → Fold %d (val_AUC=%.4f)", fold_idx, best_val_auc)

    # ── Save Artifacts ────────────────────────────────────────────────────────
    assert best_scalers is not None
    with open(TFT_SCALER_PATH,    "wb") as f: pickle.dump(best_scalers,    f)
    with open(TFT_THRESHOLD_PATH, "wb") as f: pickle.dump({"threshold": best_threshold}, f)
    with open(TFT_BACKGROUND_PATH,"wb") as f: pickle.dump(best_background, f)

    # Clean fold checkpoints
    for k in range(1, _N_SPLITS + 1):
        tmp = MODELS_DIR / f"tft_fold{k}.keras"
        if tmp.exists():
            tmp.unlink()

    avg = np.mean(fold_metrics, axis=0)
    print("\n" + "=" * 55)
    print("  TFT Cross-Validation Results")
    print("=" * 55)
    print(f"  Avg MSE:       {avg[0]:.4f}")
    print(f"  Avg ROC-AUC:   {avg[1]:.4f}   (target > 0.82)")
    print(f"  Avg Precision: {avg[2]:.4f}   (target > 0.45)")
    print(f"  Avg Recall:    {avg[3]:.4f}   (target > 0.55)")
    print(f"  Avg F1:        {avg[4]:.4f}   (target > 0.48)")
    print(f"  Threshold:     {best_threshold:.4f}")
    print("=" * 55)
    logger.info("TFT training complete. Artifacts in %s", MODELS_DIR)
    logger.info("NEXT: uvicorn main:app --reload  → /tft/status to verify")


# ---------------------------------------------------------------------------
# Entry Point
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="Train Temporal Fusion Transformer Digital Twin"
    )
    parser.add_argument("--data",   type=Path, default=DATA_PATH)
    parser.add_argument("--epochs", type=int,  default=_EPOCHS)
    args = parser.parse_args()

    try:
        train_tft(csv_path=args.data)
    except Exception:
        err = BASE_DIR / "train_tft_error.log"
        with open(err, "w") as f:
            f.write(traceback.format_exc())
        logger.error("TFT training failed — see %s", err)
        raise
