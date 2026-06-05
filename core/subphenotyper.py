"""
core/subphenotyper.py
======================
Sepsis subphenotyping — personalised medicine via patient clustering.

Classifies ICU patients into one of 4 clinically validated sepsis
phenotypes (α, β, γ, δ) from Seymour et al. (2019) JAMA and
Knox et al. (2022) Critical Care Medicine.

Phenotypes:
  Alpha (α)  — Mild inflammatory, preserved organ function (lowest mortality)
  Beta (β)   — Chronic illness, renal dysfunction, moderate inflammation
  Gamma (γ)  — Hepatic involvement, high inflammatory burden
  Delta (δ)  — Severe multi-organ failure, refractory shock (highest mortality)

Classification method:
  1. Rule-based scoring on SOFA proxy, vitals, and trends (always available)
  2. Soft probability scores for each phenotype
  3. Returns phenotype-specific treatment guidance (personalised medicine)

Why this matters:
  Delta patients need immediate vasopressors + aggressive antibiotics.
  Alpha patients over-treatment with vasopressors may cause harm.
  Same "sepsis" diagnosis — completely different optimal management.
"""

from __future__ import annotations

import logging
from typing import TypedDict

import numpy as np

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Phenotype Definitions
# ---------------------------------------------------------------------------

PHENOTYPE_CATALOGUE: dict[str, dict] = {
    "alpha": {
        "id":            "alpha",
        "label":         "α",
        "name":          "Alpha (α) — Mild Inflammatory",
        "description": (
            "Mild systemic inflammatory response with preserved organ function. "
            "Patients show moderate tachycardia and elevated WBC without "
            "haemodynamic compromise. Best prognosis of the four phenotypes."
        ),
        "mortality_range":   "5–15%",
        "characteristics": [
            "MAP typically >65 mmHg",
            "Mild leukocytosis (WBC 11–15 × 10⁹/L)",
            "Lactate <2 mmol/L",
            "Responsive to IV fluid resuscitation",
            "Single organ involvement (usually pulmonary or urinary)",
        ],
        "recommended_approach": (
            "Early broad-spectrum antibiotics within 1 hour. "
            "IV fluid resuscitation 30 mL/kg crystalloid over 3 hours. "
            "Vasopressors typically NOT required. "
            "Source control (drain abscess, remove line) if applicable. "
            "Step-down from broad to narrow spectrum after 48–72h culture results."
        ),
        "key_drugs":   ["Piperacillin-tazobactam", "Ceftriaxone + Metronidazole"],
        "monitoring":  "Hourly urine output, 4-hourly vital signs, 24h lactate recheck",
        "colour":      "#22c55e",
        "icon":        "🟢",
    },
    "beta": {
        "id":            "beta",
        "label":         "β",
        "name":          "Beta (β) — Chronic & Renal",
        "description": (
            "Chronic illness phenotype with renal dysfunction. Typically older patients "
            "with diabetes, hypertension, or CKD. Moderate haemodynamic instability "
            "with hyperglycaemia and impaired renal clearance."
        ),
        "mortality_range":   "15–30%",
        "characteristics": [
            "Renal impairment (creatinine >1.5 mg/dL)",
            "Persistent hyperglycaemia (glucose >180 mg/dL)",
            "Moderate haemodynamic instability",
            "Age typically >60 with comorbidity burden",
            "Slower response to fluid resuscitation",
        ],
        "recommended_approach": (
            "Antibiotics + careful fluid management — avoid fluid overload. "
            "Target MAP 65–70 mmHg. Consider norepinephrine early if MAP <60 despite 20 mL/kg. "
            "Insulin infusion for glucose >180 mg/dL. "
            "Dose-adjust all renally-cleared antibiotics (vancomycin, aminoglycosides). "
            "Nephrology consult if Cr >3.0 or oliguria >6h."
        ),
        "key_drugs":   ["Meropenem (renal-dosed)", "Vancomycin (trough-monitored)"],
        "monitoring":  "Hourly urine output, 2-hourly glucose, 6-hourly Cr/BUN, fluid balance",
        "colour":      "#f59e0b",
        "icon":        "🟡",
    },
    "gamma": {
        "id":            "gamma",
        "label":         "γ",
        "name":          "Gamma (γ) — Inflammatory Dominant",
        "description": (
            "High inflammatory burden with hepatic involvement. Marked leukocytosis, "
            "elevated cytokines, and coagulopathy without frank refractory shock. "
            "Often presents with high fever and altered mental status."
        ),
        "mortality_range":   "30–50%",
        "characteristics": [
            "Marked leukocytosis (WBC >15 × 10⁹/L) or leukopenia (<4)",
            "Elevated transaminases / bilirubin",
            "Developing coagulopathy (platelet decline, elevated INR)",
            "High fever (>38.5°C) with rigors",
            "MAP borderline 55–65 mmHg",
        ],
        "recommended_approach": (
            "Immediate broad-spectrum antibiotics + antifungal cover (consider Candida). "
            "Source control within 6 hours. "
            "Norepinephrine if MAP <65. Vasopressin as adjunct if NE >0.25 mcg/kg/min. "
            "Fresh frozen plasma if INR >2.0 and bleeding. "
            "Consider IVIG (2 g/kg) for toxic shock or refractory cases. "
            "Hepatology consult for bilirubin >5 mg/dL."
        ),
        "key_drugs": [
            "Meropenem + Vancomycin + Micafungin",
            "Norepinephrine + Vasopressin if escalating",
        ],
        "monitoring":  "Continuous BP, 4-hourly coags/LFTs, daily blood cultures until negative",
        "colour":      "#f97316",
        "icon":        "🟠",
    },
    "delta": {
        "id":            "delta",
        "label":         "δ",
        "name":          "Delta (δ) — Multi-Organ Failure",
        "description": (
            "Severe multi-organ dysfunction with refractory shock physiology. "
            "Highest acuity phenotype — cardiovascular collapse, encephalopathy, "
            "and failure of ≥3 organ systems. Time-critical: mortality doubles "
            "for every hour of delay in vasopressor initiation."
        ),
        "mortality_range":   "50–80%",
        "characteristics": [
            "Septic shock — MAP <65 mmHg despite ≥30 mL/kg IV fluids",
            "Multi-organ failure (≥3 systems: cardiac, renal, hepatic, respiratory, neurologic)",
            "High lactate >4 mmol/L (refractory lactic acidosis)",
            "Altered consciousness (GCS <13)",
            "Coagulopathy — DIC criteria",
        ],
        "recommended_approach": (
            "⚠️ IMMEDIATE ACTION — mortality is time-dependent.\n"
            "T+0h: Norepinephrine immediately + broad-spectrum antibiotics (don't wait for cultures). "
            "T+1h: Vasopressin 0.03 units/min if MAP still <65. "
            "T+2h: Consider hydrocortisone 200 mg/day IV if refractory. "
            "Intubation if GCS <9 or respiratory failure (PaO2/FiO2 <200). "
            "Renal replacement therapy (CRRT) for oliguria + acidosis. "
            "Ethics consultation — goals of care discussion if ≥3 organs failing >72h."
        ),
        "key_drugs": [
            "Norepinephrine (first-line vasopressor)",
            "Vasopressin + Hydrocortisone (refractory shock)",
            "Meropenem + Vancomycin + Micafungin + Anaerobic cover",
        ],
        "monitoring":  "Continuous arterial line, hourly lactate, 2-hourly ABG, ICU-level monitoring",
        "colour":      "#ef4444",
        "icon":        "🔴",
    },
}

_PHENOTYPE_ORDER = ["alpha", "beta", "gamma", "delta"]


# ---------------------------------------------------------------------------
# Feature Extraction
# ---------------------------------------------------------------------------

def _extract_features(vitals: list[dict], age: float, genetic_risk: float) -> dict:
    """Compute summarised features for phenotype classification."""
    if not vitals:
        return {}

    bp_vals    = [v["blood_pressure"] for v in vitals]
    hr_vals    = [v["heart_rate"]     for v in vitals]
    wbc_vals   = [v["inflammation"]   for v in vitals]
    glu_vals   = [v["glucose"]        for v in vitals]

    n = len(vitals)
    return {
        "avg_bp":          np.mean(bp_vals),
        "min_bp":          np.min(bp_vals),
        "avg_hr":          np.mean(hr_vals),
        "max_hr":          np.max(hr_vals),
        "avg_wbc":         np.mean(wbc_vals),
        "max_wbc":         np.max(wbc_vals),
        "avg_glucose":     np.mean(glu_vals),
        "max_glucose":     np.max(glu_vals),
        "genetic_risk":    genetic_risk,
        "age":             age,
        # Trends (last half vs first half)
        "bp_trend":        np.mean(bp_vals[n//2:]) - np.mean(bp_vals[:n//2]),
        "wbc_trend":       np.mean(wbc_vals[n//2:]) - np.mean(wbc_vals[:n//2]),
        "glucose_trend":   np.mean(glu_vals[n//2:]) - np.mean(glu_vals[:n//2]),
    }


# ---------------------------------------------------------------------------
# Rule-Based Phenotype Scorer
# ---------------------------------------------------------------------------

def _score_phenotypes(features: dict) -> dict[str, float]:
    """
    Assign a raw score to each phenotype based on clinical criteria.
    Higher score = better match. Scores are then softmax-normalised.
    """
    sofa    = features["genetic_risk"]
    avg_bp  = features["avg_bp"]
    min_bp  = features["min_bp"]
    avg_hr  = features["avg_hr"]
    avg_wbc = features["avg_wbc"]
    max_wbc = features["max_wbc"]
    avg_glu = features["avg_glucose"]
    age     = features["age"]
    wbc_tr  = features["wbc_trend"]

    scores: dict[str, float] = {"alpha": 0.0, "beta": 0.0, "gamma": 0.0, "delta": 0.0}

    # ── Alpha criteria ────────────────────────────────────────────────────────
    if sofa < 0.30:     scores["alpha"] += 4.0
    elif sofa < 0.40:   scores["alpha"] += 2.0
    if avg_bp > 95:     scores["alpha"] += 2.0
    if min_bp > 80:     scores["alpha"] += 1.5
    if avg_wbc < 2.0:   scores["alpha"] += 1.5
    if avg_hr < 100:    scores["alpha"] += 1.0
    if avg_glu < 150:   scores["alpha"] += 0.5
    if age < 50:        scores["alpha"] += 0.5

    # ── Beta criteria ─────────────────────────────────────────────────────────
    if 0.30 <= sofa < 0.60:  scores["beta"] += 3.5
    if age > 60:             scores["beta"] += 2.0
    elif age > 50:           scores["beta"] += 1.0
    if avg_glu > 180:        scores["beta"] += 2.0
    elif avg_glu > 150:      scores["beta"] += 1.0
    if 80 <= avg_bp <= 100:  scores["beta"] += 1.5
    if 2.0 <= avg_wbc <= 3.0: scores["beta"] += 1.0

    # ── Gamma criteria ────────────────────────────────────────────────────────
    if 0.50 <= sofa < 0.78:   scores["gamma"] += 3.5
    if max_wbc > 3.2:         scores["gamma"] += 2.5
    elif avg_wbc > 2.5:       scores["gamma"] += 1.5
    if wbc_tr > 0.3:          scores["gamma"] += 1.5   # rising inflammation
    if 65 <= avg_bp <= 95:    scores["gamma"] += 1.0
    if avg_hr > 110:          scores["gamma"] += 1.0
    if avg_glu > 170:         scores["gamma"] += 0.5

    # ── Delta criteria ────────────────────────────────────────────────────────
    if sofa >= 0.75:     scores["delta"] += 5.0
    elif sofa >= 0.65:   scores["delta"] += 3.5
    if min_bp < 75:      scores["delta"] += 3.0
    elif min_bp < 85:    scores["delta"] += 1.5
    if avg_wbc > 3.0:    scores["delta"] += 2.0
    if avg_hr > 120:     scores["delta"] += 1.5
    if avg_glu > 200:    scores["delta"] += 1.0
    if wbc_tr > 0.5:     scores["delta"] += 1.0   # rapidly worsening

    return scores


def _softmax(scores: dict[str, float]) -> dict[str, float]:
    """Convert raw scores to probabilities via softmax."""
    vals   = np.array([scores[p] for p in _PHENOTYPE_ORDER], dtype=np.float64)
    exp_v  = np.exp(vals - vals.max())
    probs  = exp_v / exp_v.sum()
    return {p: round(float(probs[i]), 4) for i, p in enumerate(_PHENOTYPE_ORDER)}


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def classify_patient(
    vitals:       list[dict],
    age:          float,
    genetic_risk: float,
) -> dict:
    """
    Classify a patient into a sepsis subphenotype.

    Args:
        vitals:       List of vital sign dicts
        age:          Patient age (years)
        genetic_risk: SOFA severity proxy (0.0–1.0)

    Returns:
        dict with: phenotype, phenotype_info, probabilities, confidence,
                   recommended_approach, clinical_summary
    """
    if not vitals:
        raise ValueError("At least one vital reading is required.")

    features    = _extract_features(vitals, age, genetic_risk)
    raw_scores  = _score_phenotypes(features)
    probs       = _softmax(raw_scores)

    # Primary phenotype = highest probability
    phenotype = max(probs, key=lambda k: probs[k])
    prob      = probs[phenotype]
    info      = PHENOTYPE_CATALOGUE[phenotype]

    # Confidence level
    sorted_probs = sorted(probs.values(), reverse=True)
    margin       = sorted_probs[0] - sorted_probs[1]
    if margin > 0.30:
        confidence = "High"
    elif margin > 0.15:
        confidence = "Moderate"
    else:
        confidence = "Low"

    # Build probability table for display
    probability_table = [
        {
            "phenotype":   p,
            "label":       PHENOTYPE_CATALOGUE[p]["label"],
            "name":        PHENOTYPE_CATALOGUE[p]["name"],
            "probability": probs[p],
            "colour":      PHENOTYPE_CATALOGUE[p]["colour"],
        }
        for p in sorted(_PHENOTYPE_ORDER, key=lambda k: probs[k], reverse=True)
    ]

    clinical_summary = (
        f"Patient classified as **{info['name']}** phenotype "
        f"(probability: {prob:.0%}, confidence: {confidence}). "
        f"Estimated 30-day mortality: {info['mortality_range']}. "
        f"{info['description']}"
    )

    return {
        "phenotype":          phenotype,
        "phenotype_info":     info,
        "probability":        prob,
        "confidence":         confidence,
        "probabilities":      probs,
        "probability_table":  probability_table,
        "clinical_summary":   clinical_summary,
        "recommended_approach": info["recommended_approach"],
        "key_drugs":          info["key_drugs"],
        "monitoring_plan":    info["monitoring"],
        "features_used": {
            "sofa_proxy":   round(features["genetic_risk"], 3),
            "avg_bp":       round(features["avg_bp"],       1),
            "avg_hr":       round(features["avg_hr"],       1),
            "avg_wbc":      round(features["avg_wbc"],      3),
            "avg_glucose":  round(features["avg_glucose"],  1),
            "age":          age,
        },
    }


def get_phenotype_catalogue() -> dict:
    """Return all 4 phenotype definitions for the catalogue view."""
    return {
        "phenotypes": list(PHENOTYPE_CATALOGUE.values()),
        "total":      len(PHENOTYPE_CATALOGUE),
        "source": "Seymour et al. (2019) JAMA; Knox et al. (2022) Crit Care Med",
        "note": (
            "Phenotype classification uses SOFA severity proxy, vital sign patterns, "
            "and clinical trends. Probabilities are model estimates — "
            "always integrate with clinical assessment."
        ),
    }
