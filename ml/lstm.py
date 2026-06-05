"""
ml/lstm.py
===========
Digital Twin LSTM architecture v2 — improved for ICU sepsis class imbalance.

Changes from v1:
  - LSTM units: 64->128, 32->64 (more temporal capacity)
  - Static pathway: 16->32
  - Fusion layer: 32->64
  - Dropout: 0.2->0.3 (prevent overfitting on upsampled positives)
  - BatchNormalization added after fusion
  - L2 regularization: 1e-4->1e-3
  - Learning rate: 1e-3->5e-4
  - Loss weights: next_vitals=1.0, outcome_risk=3.0
  - Gradient clipping (clipnorm=1.0)
  - Precision/Recall metrics at threshold=0.3
"""

from __future__ import annotations

import tensorflow as tf
from tensorflow.keras import layers, Model, regularizers

_LSTM_UNITS_1  = 128
_LSTM_UNITS_2  = 64
_STATIC_UNITS  = 32
_FUSION_UNITS  = 64
_DROPOUT_RATE  = 0.3
_LEARNING_RATE = 5e-4
_L2_REG        = 1e-3


def build_lstm_model(
    timesteps:  int = 12,
    num_vitals: int = 4,
    num_static: int = 6,
) -> tf.keras.Model:
    """
    Build and compile the Digital Twin LSTM model v2.

    Architecture:
        Temporal:    vitals(12,4) -> LSTM(128,seq) -> LSTM(64) -> temporal(64)
        Static:      static(6)   -> Dense(32,relu)             -> static(32)
        Fusion:      Concat(96)  -> BN -> Dense(64,relu,L2)   -> z(64)
        Vitals head: Dropout(z)  -> Dense(4, linear)           -> next_vitals
        Risk head:   Dropout(z)  -> Dense(1, sigmoid)          -> outcome_risk

    Key design choices:
        - training=True in Dropout: MC Dropout active at inference
        - outcome_risk loss weighted 3x: forces focus on sepsis detection
        - BatchNorm: stabilises training with imbalanced batches
        - recurrent_dropout=0.1 in LSTM: regularises temporal path
    """

    # ── Temporal Pathway ──────────────────────────────────────────────────────
    vitals_input = tf.keras.Input(shape=(timesteps, num_vitals), name="vitals_input")

    x = layers.LSTM(
        units=_LSTM_UNITS_1,
        return_sequences=True,
        kernel_regularizer=regularizers.l2(_L2_REG),
        recurrent_dropout=0.1,
        name="lstm_1",
    )(vitals_input)

    x = layers.LSTM(
        units=_LSTM_UNITS_2,
        return_sequences=False,
        kernel_regularizer=regularizers.l2(_L2_REG),
        name="lstm_2",
    )(x)

    # ── Static Pathway ────────────────────────────────────────────────────────
    static_input = tf.keras.Input(shape=(num_static,), name="static_input")

    y = layers.Dense(
        units=_STATIC_UNITS,
        activation="relu",
        kernel_regularizer=regularizers.l2(_L2_REG),
        name="static_dense",
    )(static_input)

    # ── Fusion ────────────────────────────────────────────────────────────────
    combined = layers.Concatenate(name="fusion_concat")([x, y])
    combined = layers.BatchNormalization(name="fusion_bn")(combined)

    z = layers.Dense(
        units=_FUSION_UNITS,
        activation="relu",
        kernel_regularizer=regularizers.l2(_L2_REG),
        name="fusion_dense",
    )(combined)

    # ── Output Heads — Independent MC Dropout ────────────────────────────────
    # training=True: Dropout stays active during predict() for MC sampling
    z_vit       = layers.Dropout(rate=_DROPOUT_RATE, name="dropout_vitals")(z, training=True)
    next_vitals = layers.Dense(units=num_vitals, activation="linear", name="next_vitals")(z_vit)

    z_risk       = layers.Dropout(rate=_DROPOUT_RATE, name="dropout_risk")(z, training=True)
    outcome_risk = layers.Dense(units=1, activation="sigmoid", name="outcome_risk")(z_risk)

    # ── Assembly ──────────────────────────────────────────────────────────────
    model = Model(
        inputs=[vitals_input, static_input],
        outputs=[next_vitals, outcome_risk],
        name="DigitalTwinLSTM_v2",
    )

    model.compile(
        optimizer=tf.keras.optimizers.Adam(
            learning_rate=_LEARNING_RATE,
            clipnorm=1.0,
        ),
        loss={
            "next_vitals":  "mse",
            "outcome_risk": "binary_crossentropy",
        },
        loss_weights={
            "next_vitals":  1.0,
            "outcome_risk": 3.0,
        },
        metrics={
            "outcome_risk": [
                "accuracy",
                tf.keras.metrics.AUC(name="auc", num_thresholds=200),
                tf.keras.metrics.Precision(name="precision", thresholds=0.3),
                tf.keras.metrics.Recall(name="recall",    thresholds=0.3),
            ],
        },
    )

    return model


def count_parameters(model: tf.keras.Model) -> dict[str, int]:
    trainable     = int(sum(tf.size(w).numpy() for w in model.trainable_weights))
    non_trainable = int(sum(tf.size(w).numpy() for w in model.non_trainable_weights))
    return {
        "trainable":     trainable,
        "non_trainable": non_trainable,
        "total":         trainable + non_trainable,
    }


if __name__ == "__main__":
    import numpy as np

    print("Building Digital Twin LSTM v2...")
    model = build_lstm_model()
    model.summary()
    params = count_parameters(model)
    print(f"\nTrainable:     {params['trainable']:,}")
    print(f"Non-trainable: {params['non_trainable']:,}")
    print(f"Total:         {params['total']:,}")

    print("\nVerifying MC Dropout is active at inference...")
    v  = np.random.randn(5, 12, 4).astype(np.float32)
    s  = np.random.randn(5, 6).astype(np.float32)
    p1 = model.predict({"vitals_input": v, "static_input": s}, verbose=0)
    p2 = model.predict({"vitals_input": v, "static_input": s}, verbose=0)
    diff = float(np.mean(np.abs(p1[1] - p2[1])))
    print(f"  MC Dropout {'ACTIVE' if diff > 0 else 'WARNING: NOT ACTIVE'} — mean diff: {diff:.4f}")