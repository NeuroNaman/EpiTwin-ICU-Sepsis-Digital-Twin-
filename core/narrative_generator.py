"""
core/narrative_generator.py
============================
Converts Digital Twin ML output into clinical English narratives
using Groq LLM (llama-3.3-70b-versatile).

Gracefully degrades to None when Groq is unavailable — the API
still works fully without GenAI; narratives are simply absent.
"""

from __future__ import annotations

import logging
from typing import Any

from core.config import settings

logger = logging.getLogger(__name__)

_groq_client = None


def _get_groq_client():
    global _groq_client
    if _groq_client is not None:
        return _groq_client
    if not settings.groq_available:
        return None
    try:
        from groq import Groq
        _groq_client = Groq(api_key=settings.GROQ_API_KEY)
        logger.info("Groq client initialised — model: %s", settings.GROQ_MODEL_PRIMARY)
        return _groq_client
    except ImportError:
        logger.warning("groq package not installed. Run: pip install groq")
        return None
    except Exception as e:
        logger.warning("Groq client init failed: %s", e)
        return None


_SYSTEM_PROMPT = """You are a clinical AI assistant embedded in an ICU sepsis 
Digital Twin system. Translate ML model outputs into clear, actionable clinical 
narratives for ICU physicians.

Rules:
- Be concise and clinical — 3 to 5 sentences maximum
- Use standard ICU/sepsis terminology (qSOFA, MAP, SIRS, septic shock, SOFA)
- Always mention the recommended intervention and projected risk change
- Flag urgency when risk is high (> 0.6) or uncertainty is high (> 0.15)
- Never make definitive diagnostic claims — frame as "model projects" or "analysis suggests"
- Do not repeat numbers verbatim — interpret them clinically
- Write in third person (e.g. "The patient", not "Your patient")
"""


def generate_treatment_narrative(
    patient_age:       float,
    sofa_proxy:        float,
    ranked_treatments: list[dict],
    confidence:        Any,
    trend_direction:   str | None = None,
    condition:         str | None = None,
) -> str | None:
    """Generate clinical narrative for treatment comparison results."""
    client = _get_groq_client()
    if client is None or not ranked_treatments:
        return None

    best  = ranked_treatments[0]
    worst = ranked_treatments[-1]

    context = f"""
Patient Context:
- Age: {patient_age:.0f} years
- Condition: {condition or 'ICU sepsis patient'}
- SOFA severity proxy: {sofa_proxy:.2f} ({'High' if sofa_proxy > 0.6 else 'Moderate' if sofa_proxy > 0.3 else 'Low'})
- Vital trend: {trend_direction or 'Unknown'}

ML Model Output:
- Recommended intervention: {best.get('display_name', best.get('treatment'))}
- Current sepsis risk (no intervention): {best.get('baseline_risk', 0):.1%}
- Projected risk with recommendation: {best.get('final_risk_score', 0):.1%}
- Absolute risk reduction: {best.get('improvement', 0):.1%}
- Model confidence: {getattr(confidence, 'confidence', 'Unknown')}
- Uncertainty level: {getattr(confidence, 'risk_uncertainty', 0):.3f}
- Least effective option: {worst.get('display_name', worst.get('treatment'))} (risk: {worst.get('final_risk_score', 0):.1%})

Generate a 3-5 sentence clinical narrative summarising this for an ICU physician.
"""

    try:
        response = client.chat.completions.create(
            model=settings.GROQ_MODEL_PRIMARY,
            messages=[
                {"role": "system", "content": _SYSTEM_PROMPT},
                {"role": "user",   "content": context},
            ],
            temperature=0.1,
            max_tokens=300,
        )
        narrative = response.choices[0].message.content.strip()
        logger.info("Treatment narrative generated (%d chars)", len(narrative))
        return narrative
    except Exception as e:
        logger.warning("Narrative generation failed: %s", e)
        return None


def generate_prognosis_narrative(
    patient_age:    float,
    sofa_proxy:     float,
    severity_score: float,
    risk_level:     str,
    condition:      str | None = None,
) -> str | None:
    """Generate clinical narrative for prognosis results."""
    client = _get_groq_client()
    if client is None:
        return None

    context = f"""
Patient Context:
- Age: {patient_age:.0f} years
- Condition: {condition or 'ICU sepsis patient'}
- SOFA severity proxy: {sofa_proxy:.2f}

Prognosis Without Intervention:
- Projected risk score: {severity_score:.1%}
- Risk classification: {risk_level}

Generate a 2-3 sentence clinical summary of this prognosis and the urgency 
of intervention for an ICU physician.
"""

    try:
        response = client.chat.completions.create(
            model=settings.GROQ_MODEL_PRIMARY,
            messages=[
                {"role": "system", "content": _SYSTEM_PROMPT},
                {"role": "user",   "content": context},
            ],
            temperature=0.1,
            max_tokens=200,
        )
        return response.choices[0].message.content.strip()
    except Exception as e:
        logger.warning("Prognosis narrative failed: %s", e)
        return None


def generate_anomaly_narrative(
    patient_age:    float,
    anomaly_result: Any,
    condition:      str | None = None,
) -> str | None:
    """Generate clinical narrative for anomaly detection alerts."""
    client = _get_groq_client()
    if client is None or not anomaly_result.is_anomaly:
        return None

    flagged = ", ".join(
        f"{f.vital.replace('_', ' ')} (value={f.value:.1f}, z={f.z_score:.1f}σ)"
        for f in anomaly_result.flagged_vitals
    )

    context = f"""
Patient Context:
- Age: {patient_age:.0f} years
- Condition: {condition or 'ICU sepsis patient'}

Anomaly Detection Alert:
- Severity: {anomaly_result.severity.upper()}
- Flagged vitals: {flagged}
- Action required: {anomaly_result.action_required}

Generate a 2-sentence urgent clinical alert for the ICU nurse/physician.
"""

    try:
        response = client.chat.completions.create(
            model=settings.GROQ_MODEL_PRIMARY,
            messages=[
                {"role": "system", "content": _SYSTEM_PROMPT},
                {"role": "user",   "content": context},
            ],
            temperature=0.1,
            max_tokens=150,
        )
        return response.choices[0].message.content.strip()
    except Exception as e:
        logger.warning("Anomaly narrative failed: %s", e)
        return None
