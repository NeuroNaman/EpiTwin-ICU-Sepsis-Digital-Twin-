"""
ml/tft.py
==========
Temporal Fusion Transformer (TFT) for ICU Sepsis Digital Twin.

Based on: "Temporal Fusion Transformers for Interpretable Multi-horizon
Time Series Forecasting" — Lim et al., 2021 (arXiv:1912.09363).

Key advantages over the LSTM Digital Twin:
  - Variable Selection Networks (VSN): learns which vital signs matter
    most at each timestep — doctors can see feature importance per step.
  - Interpretable Multi-Head Attention: attention weights reveal WHICH
    past timesteps the model focused on — full temporal interpretability.
  - Static Covariate Encoders: patient demographics guide temporal
    processing directly (not just concatenated at the end like LSTM).
  - Gated Residual Networks (GRN): richer non-linear representations
    with skip connections and ELU activations throughout.

Architecture:
  Static:  static(6) → GRN → 4 context vectors (enrichment/h/c/decoder)
  Temporal: vitals(12,4) → VSN(+static_context) → LSTM(+static_h,c)
            → Temporal Self-Attention → Add&Norm → GRN → Add&Norm
  Heads:    last-step → Dense(4) → next_vitals
            avg-pool  → Dense(1,sigmoid) → outcome_risk

Usage:
    from ml.tft import build_tft_model, get_attention_model
    model = build_tft_model()
    model.summary()
"""

from __future__ import annotations

import tensorflow as tf
from tensorflow.keras import layers, Model, regularizers

# ---------------------------------------------------------------------------
# Hyperparameters
# ---------------------------------------------------------------------------

_D_MODEL        = 64    # hidden dimension throughout
_N_HEADS        = 4     # attention heads
_DROPOUT        = 0.1   # dropout rate
_L2             = 1e-4  # L2 regularisation
_LSTM_UNITS     = 64    # LSTM hidden size (same as d_model for residuals)
_LEARNING_RATE  = 3e-4


# ---------------------------------------------------------------------------
# Building Block: Gated Residual Network (GRN)
# ---------------------------------------------------------------------------

class GRN(layers.Layer):
    """
    Gated Residual Network — core non-linear block of the TFT.

    GRN(x, context=None):
      h = ELU( W1·x + W_c·context + b1 )
      h = Dropout( W2·h + b2 )
      gate = Sigmoid( W3·[x; h] )
      residual = LayerNorm( skip(x) + gate ⊙ h )

    The gating mechanism allows the network to skip irrelevant
    computations entirely — more expressive than standard MLP.
    """

    def __init__(self, units: int, dropout: float = _DROPOUT,
                 use_context: bool = False, **kwargs):
        super().__init__(**kwargs)
        self.units       = units
        self.use_context = use_context

        self.dense1    = layers.Dense(units, use_bias=True)
        self.dense2    = layers.Dense(units, use_bias=True)
        self.gate      = layers.Dense(units, activation="sigmoid")
        self.skip      = layers.Dense(units, use_bias=False)
        self.dropout   = layers.Dropout(dropout)
        self.layernorm = layers.LayerNormalization()
        self.elu       = layers.Activation("elu")

        if use_context:
            self.context_dense = layers.Dense(units, use_bias=False)

    def compute_output_shape(self, input_shape):
        """Required by TimeDistributed and Keras shape inference."""
        return input_shape[:-1] + (self.units,)

    def call(self, x, context=None, training=False):
        # Primary path
        h = self.dense1(x)
        if self.use_context and context is not None:
            h = h + self.context_dense(context)
        h = self.elu(h)
        h = self.dense2(h)
        h = self.dropout(h, training=training)

        # Gating
        g = self.gate(h)
        h = g * h

        # Skip + LayerNorm
        if x.shape[-1] != self.units:
            x = self.skip(x)
        return self.layernorm(x + h)

    def get_config(self):
        cfg = super().get_config()
        cfg.update({"units": self.units, "dropout": _DROPOUT,
                    "use_context": self.use_context})
        return cfg


# ---------------------------------------------------------------------------
# Building Block: Variable Selection Network (VSN)
# ---------------------------------------------------------------------------

class VariableSelectionNetwork(layers.Layer):
    """
    Variable Selection Network — learns which inputs matter at each timestep.

    For n input variables, VSN:
      1. Processes each variable independently through a GRN
      2. Computes a softmax weight vector over all variables
         (conditioned on static context)
      3. Returns the weighted sum — a single representation per timestep

    The softmax weights are returned for interpretability:
    they show which vitals drove the model's decision at each step.
    """

    def __init__(self, num_vars: int, units: int, dropout: float = _DROPOUT,
                 **kwargs):
        super().__init__(**kwargs)
        self.num_vars   = num_vars
        self.units      = units

        # Per-variable GRNs
        self.var_grns   = [GRN(units, dropout, use_context=True, name=f"var_grn_{i}")
                           for i in range(num_vars)]
        # Weight selection GRN + softmax
        self.weight_grn = GRN(num_vars, dropout, use_context=True, name="vsn_weight_grn")
        self.softmax    = layers.Softmax(axis=-1)
        self.dense_flat = layers.Dense(units)

    def call(self, x, context=None, training=False):
        # x: (batch, time, num_vars)  OR  (batch, num_vars)
        is_temporal = (len(x.shape) == 3)

        # Process each variable independently
        var_outputs = []
        for i, grn in enumerate(self.var_grns):
            if is_temporal:
                xi = x[:, :, i:i+1]  # (batch, time, 1)
                xi = tf.repeat(xi, self.units, axis=-1)  # (batch, time, units)
            else:
                xi = x[:, i:i+1]  # (batch, 1)
                xi = tf.repeat(xi, self.units, axis=-1)  # (batch, units)
            var_outputs.append(grn(xi, context=context, training=training))

        # Stack: (batch, [time,] units, num_vars)
        stacked = tf.stack(var_outputs, axis=-1)

        # Compute selection weights
        flat_x    = self.dense_flat(x)  # (batch, [time,] units)
        weights   = self.weight_grn(flat_x, context=context, training=training)
        weights   = self.softmax(weights)  # (batch, [time,] num_vars)

        # Weighted sum: (batch, [time,] units)
        # expand weights for broadcast: (batch, [time,] 1, num_vars)
        weights_exp = tf.expand_dims(weights, axis=-2)
        output = tf.reduce_sum(stacked * weights_exp, axis=-1)

        return output, weights

    def get_config(self):
        cfg = super().get_config()
        cfg.update({"num_vars": self.num_vars, "units": self.units})
        return cfg


# ---------------------------------------------------------------------------
# Building Block: Interpretable Multi-Head Attention
# ---------------------------------------------------------------------------

class InterpretableMultiHeadAttention(layers.Layer):
    """
    Interpretable MHA — value weights are shared across heads so
    attention maps can be averaged into a single interpretable matrix.

    Lim et al. (2021): "The key innovation is sharing value weights
    across heads, which enables a single set of interpretable attention
    weights to be extracted."

    Returns:
        output:           (batch, time, d_model)
        attention_weights:(batch, n_heads, time, time) — for viz
    """

    def __init__(self, d_model: int, n_heads: int, dropout: float = _DROPOUT,
                 **kwargs):
        super().__init__(**kwargs)
        assert d_model % n_heads == 0
        self.d_model  = d_model
        self.n_heads  = n_heads
        self.d_head   = d_model // n_heads

        self.W_q      = [layers.Dense(self.d_head, use_bias=False)
                         for _ in range(n_heads)]
        self.W_k      = [layers.Dense(self.d_head, use_bias=False)
                         for _ in range(n_heads)]
        # Shared value projection across heads
        self.W_v      = layers.Dense(self.d_head, use_bias=False)
        self.W_out    = layers.Dense(d_model)
        self.dropout  = layers.Dropout(dropout)
        self.scale    = self.d_head ** -0.5

    def call(self, x, training=False):
        # x: (batch, time, d_model)
        V = self.W_v(x)  # shared values: (batch, time, d_head)

        heads   = []
        weights = []
        for i in range(self.n_heads):
            Q = self.W_q[i](x)  # (batch, time, d_head)
            K = self.W_k[i](x)

            # Scaled dot-product attention
            scores = tf.matmul(Q, K, transpose_b=True) * self.scale
            attn   = tf.nn.softmax(scores, axis=-1)   # (batch, time, time)
            attn   = self.dropout(attn, training=training)
            heads.append(tf.matmul(attn, V))           # (batch, time, d_head)
            weights.append(attn)

        # Concatenate heads and project
        concat  = tf.concat(heads, axis=-1)            # (batch, time, d_model)
        output  = self.W_out(concat)

        # Stack attention weights for interpretability
        attn_stack = tf.stack(weights, axis=1)         # (batch, n_heads, time, time)
        return output, attn_stack

    def get_config(self):
        cfg = super().get_config()
        cfg.update({"d_model": self.d_model, "n_heads": self.n_heads})
        return cfg


# ---------------------------------------------------------------------------
# TFT Model Builder
# ---------------------------------------------------------------------------

def build_tft_model(
    timesteps:  int = 12,
    num_vitals: int = 4,
    num_static: int = 6,
) -> tf.keras.Model:
    """
    Build and compile the Temporal Fusion Transformer v1.

    Inputs:
        vitals_input: (batch, 12, 4)
        static_input: (batch, 6)

    Outputs:
        next_vitals:   (batch, 4)   — predicted next vital values
        outcome_risk:  (batch, 1)   — sepsis risk probability

    The attention weights are accessible via get_attention_model().

    Returns:
        Compiled Keras model (same interface as build_lstm_model).
    """

    d = _D_MODEL

    # ── Inputs ────────────────────────────────────────────────────────────────
    vitals_in = tf.keras.Input(shape=(timesteps, num_vitals), name="vitals_input")
    static_in = tf.keras.Input(shape=(num_static,),           name="static_input")

    # ── Static Covariate Encoder ──────────────────────────────────────────────
    # Produce 4 context vectors: enrichment, lstm_h, lstm_c, decoder
    static_enc  = GRN(d, use_context=False, name="static_enc")(static_in)
    ctx_enrich  = layers.Dense(d, name="ctx_enrichment")(static_enc)
    ctx_h       = layers.Dense(_LSTM_UNITS, name="ctx_lstm_h")(static_enc)
    ctx_c       = layers.Dense(_LSTM_UNITS, name="ctx_lstm_c")(static_enc)

    # Expand context for temporal use: (batch, d) → (batch, timesteps, d)
    ctx_temporal = layers.RepeatVector(timesteps, name="ctx_repeat")(ctx_enrich)
    # ctx_temporal: (batch, timesteps, d)

    # ── Variable Selection Network ────────────────────────────────────────────
    vsn_layer  = VariableSelectionNetwork(num_vitals, d, name="vsn")
    vsn_out, vsn_weights = vsn_layer(vitals_in, context=ctx_temporal)
    # vsn_out: (batch, timesteps, d)

    # ── Locality Enhancement — LSTM with static initial state ────────────────
    # ctx_h / ctx_c are (batch, units) — pass directly as LSTM initial_state
    lstm_out = layers.LSTM(
        _LSTM_UNITS,
        return_sequences=True,
        kernel_regularizer=regularizers.l2(_L2),
        recurrent_dropout=0.05,
        name="temporal_lstm",
    )(vsn_out, initial_state=[ctx_h, ctx_c])

    # Add & Norm after LSTM
    lstm_out = layers.Add()([vsn_out, lstm_out])
    lstm_out = layers.LayerNormalization(name="lstm_norm")(lstm_out)

    # ── Interpretable Multi-Head Attention ───────────────────────────────────
    mha_layer = InterpretableMultiHeadAttention(d, _N_HEADS, name="temporal_attn")
    attn_out, attn_weights = mha_layer(lstm_out)

    # Gate + Add & Norm
    attn_gate = layers.Dense(d, activation="sigmoid", name="attn_gate")(attn_out)
    attn_out  = attn_gate * attn_out
    attn_out  = layers.Add()([lstm_out, attn_out])
    attn_out  = layers.LayerNormalization(name="attn_norm")(attn_out)

    # Position-wise feed-forward (GRN applied directly — handles temporal tensor natively)
    grn_final = GRN(d, name="positionwise_grn")
    ff_out    = grn_final(attn_out)   # (batch, time, d) — no TimeDistributed needed

    # Final Add & Norm
    ff_out = layers.Add()([attn_out, ff_out])
    ff_out = layers.LayerNormalization(name="ff_norm")(ff_out)

    # ── Output Heads ──────────────────────────────────────────────────────────
    # Next vitals: use last timestep
    last_step   = layers.Lambda(lambda z: z[:, -1, :], name="last_step")(ff_out)
    z_vit       = layers.Dropout(_DROPOUT, name="dropout_vitals")(last_step, training=True)
    next_vitals = layers.Dense(num_vitals, activation="linear", name="next_vitals")(z_vit)

    # Risk: average pool over time for global context
    avg_pool     = layers.GlobalAveragePooling1D(name="risk_pool")(ff_out)
    z_risk       = layers.Dropout(_DROPOUT, name="dropout_risk")(avg_pool, training=True)
    outcome_risk = layers.Dense(1, activation="sigmoid", name="outcome_risk")(z_risk)

    # ── Assemble ──────────────────────────────────────────────────────────────
    model = Model(
        inputs  = [vitals_in, static_in],
        outputs = [next_vitals, outcome_risk],
        name    = "DigitalTwinTFT_v1",
    )

    model.compile(
        optimizer=tf.keras.optimizers.Adam(
            learning_rate=_LEARNING_RATE, clipnorm=1.0,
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


# ---------------------------------------------------------------------------
# Attention Extraction Model (inference-time interpretability)
# ---------------------------------------------------------------------------

def get_attention_model(trained_tft: tf.keras.Model) -> tf.keras.Model:
    """
    Wrap a trained TFT to also return attention weights and VSN weights.

    Returns:
        Model with outputs: [next_vitals, outcome_risk,
                             attention_weights, vsn_weights]
    Where:
        attention_weights: (batch, n_heads, time, time)
        vsn_weights:       (batch, time, num_vitals)
    """
    attn_layer = trained_tft.get_layer("temporal_attn")
    vsn_layer  = trained_tft.get_layer("vsn")

    # Re-run the model to capture intermediate outputs
    vitals_in  = trained_tft.input[0]
    static_in  = trained_tft.input[1]

    # Walk through layers to extract intermediate tensors
    # (We rebuild the interpretable outputs from the trained weights)
    try:
        attn_weights_tensor = attn_layer.output[1]  # (batch, heads, T, T)
        vsn_weights_tensor  = vsn_layer.output[1]   # (batch, T, num_vitals)

        interpret_model = Model(
            inputs  = [vitals_in, static_in],
            outputs = [
                trained_tft.output[0],   # next_vitals
                trained_tft.output[1],   # outcome_risk
                attn_weights_tensor,     # attention_weights
                vsn_weights_tensor,      # vsn_weights
            ],
            name = "TFT_Interpretable",
        )
        return interpret_model
    except Exception:
        # Fallback: return original model if intermediate extraction fails
        return trained_tft


# ---------------------------------------------------------------------------
# Quick test
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    import numpy as np

    print("Building TFT Digital Twin v1...")
    model = build_tft_model()
    model.summary()

    total_params = model.count_params()
    print(f"\nTotal parameters: {total_params:,}")

    print("\nVerifying MC Dropout is active at inference...")
    v  = np.random.randn(4, 12, 4).astype(np.float32)
    s  = np.random.randn(4, 6).astype(np.float32)
    p1 = model.predict({"vitals_input": v, "static_input": s}, verbose=0)
    p2 = model.predict({"vitals_input": v, "static_input": s}, verbose=0)
    diff = float(np.mean(np.abs(p1[1] - p2[1])))
    print(f"  MC Dropout {'ACTIVE' if diff > 0 else 'NOT ACTIVE'} — mean diff: {diff:.4f}")

    print("\nBuilding interpretability model...")
    interp = get_attention_model(model)
    out = interp.predict({"vitals_input": v, "static_input": s}, verbose=0)
    print(f"  Outputs: {[o.shape for o in out]}")
    print("TFT build OK.")
