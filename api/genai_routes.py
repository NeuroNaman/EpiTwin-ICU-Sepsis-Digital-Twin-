"""
api/genai_routes.py
====================
GenAI / Agentic AI endpoints for the Digital Twin API.

Prefix: /genai
Auth:   Required per-endpoint

Endpoints:
    GET  /genai/status                    — check GenAI availability
    POST /genai/agent/chat                — Clinical AI Agent (ReAct + Groq)
    POST /genai/patient/{id}/ask          — RAG Q&A for a specific patient
    POST /genai/icu/ask                   — RAG Q&A across all ICU patients
    POST /genai/narrative/treatment       — clinical narrative for treatment results
    POST /genai/narrative/prognosis       — clinical narrative for prognosis

All endpoints gracefully degrade with 503 if GROQ_API_KEY is not configured.
"""

from __future__ import annotations

import logging

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field

from core.config import settings
from middleware.auth import verify_token

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/genai", tags=["GenAI — Agentic Clinical AI"])


# ---------------------------------------------------------------------------
# Request Schemas
# ---------------------------------------------------------------------------

class AgentChatRequest(BaseModel):
    message: str = Field(
        ...,
        example="Give me a full assessment of patient 3 and recommend a treatment plan",
        description="Natural language query for the clinical AI agent",
    )


class PatientAskRequest(BaseModel):
    question: str = Field(
        ...,
        example="What was the patient's highest risk period?",
        description="Natural language question about this patient's clinical history",
    )


class ICUAskRequest(BaseModel):
    question: str = Field(
        ...,
        example="Which patients are currently deteriorating and need immediate attention?",
        description="Natural language question about the ICU overall",
    )


class NarrativeTreatmentRequest(BaseModel):
    patient_age:       float
    sofa_proxy:        float
    ranked_treatments: list[dict]
    confidence_level:  str   = Field(..., example="HIGH")
    risk_uncertainty:  float = Field(..., example=0.031)
    trend_direction:   str | None = None
    condition:         str | None = None


class NarrativePrognosisRequest(BaseModel):
    patient_age:    float
    sofa_proxy:     float
    severity_score: float
    risk_level:     str
    condition:      str | None = None


# ---------------------------------------------------------------------------
# GenAI Guard
# ---------------------------------------------------------------------------

def _require_genai():
    if not settings.groq_available:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=(
                "GenAI features are not available. "
                "Set GROQ_API_KEY in your .env file and ensure GENAI_ENABLED=true. "
                "Get a free API key at: https://console.groq.com"
            ),
        )


# ---------------------------------------------------------------------------
# Endpoints
# ---------------------------------------------------------------------------

@router.get("/status", summary="Check GenAI availability and model configuration")
def genai_status():
    return {
        "genai_enabled":     settings.GENAI_ENABLED,
        "groq_api_key_set":  bool(settings.GROQ_API_KEY) and settings.GROQ_API_KEY != "your_groq_api_key_here",
        "groq_available":    settings.groq_available,
        "primary_model":     settings.GROQ_MODEL_PRIMARY,
        "fast_model":        settings.GROQ_MODEL_FAST,
        "rag_store":         settings.RAG_PERSIST_DIR,
        "features": {
            "clinical_agent":       settings.groq_available,
            "rag_patient_qa":       settings.groq_available,
            "rag_icu_qa":           settings.groq_available,
            "narrative_generation": settings.groq_available,
        },
        "setup_instructions": (
            None if settings.groq_available else
            "1. Visit https://console.groq.com and create a free account. "
            "2. Generate an API key. "
            "3. Add GROQ_API_KEY=your_key to your .env file. "
            "4. Restart the server."
        ),
    }


@router.post(
    "/agent/chat",
    summary="Clinical AI Agent — autonomous multi-step clinical decision support",
    description=(
        "Uses ReAct (Reason + Act) pattern to autonomously call Digital Twin tools, "
        "run simulations, check anomalies, and synthesise a comprehensive clinical response."
    ),
    dependencies=[Depends(verify_token)],
)
def agent_chat(request: AgentChatRequest):
    _require_genai()

    try:
        from agent.clinical_agent import ClinicalAgent
        agent  = ClinicalAgent()
        result = agent.run(request.message)

        logger.info(
            "Agent chat — tools: %s, steps: %d, success: %s",
            result["tools_used"], len(result["steps"]), result["success"],
        )

        return {
            "query":       request.message,
            "answer":      result["answer"],
            "tools_used":  result["tools_used"],
            "steps_taken": len(result["steps"]),
            "success":     result["success"],
            "model":       settings.GROQ_MODEL_PRIMARY,
        }

    except HTTPException:
        raise
    except Exception:
        logger.exception("Agent chat error")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Clinical agent failed. Please try again.",
        )


@router.post(
    "/patient/{patient_id}/ask",
    summary="RAG Q&A — ask natural language questions about a specific patient's history",
    dependencies=[Depends(verify_token)],
)
def patient_ask(patient_id: int, request: PatientAskRequest):
    _require_genai()

    try:
        from db.database import SessionLocal, PatientProfile
        from rag.qa_chain import answer_patient_question

        db = SessionLocal()
        try:
            profile = db.query(PatientProfile).filter(
                PatientProfile.patient_id == patient_id
            ).first()
            patient_name = profile.name if profile else f"Patient {patient_id}"
        finally:
            db.close()

        result = answer_patient_question(
            patient_id=patient_id,
            question=request.question,
            patient_name=patient_name,
        )

        logger.info(
            "RAG Q&A patient %d — '%s...' (%d docs)",
            patient_id, request.question[:40], result.get("context_used", 0),
        )

        return {
            "patient_id":   patient_id,
            "question":     request.question,
            "answer":       result["answer"],
            "sources_used": result["context_used"],
            "sources":      result["sources"],
            "model":        settings.GROQ_MODEL_FAST,
        }

    except HTTPException:
        raise
    except Exception:
        logger.exception("Patient RAG Q&A error for patient %d", patient_id)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="RAG Q&A failed. Please try again.",
        )


@router.post(
    "/icu/ask",
    summary="RAG Q&A — ask questions about the entire ICU (all patients)",
    description="Ideal for shift handover summaries, triage prioritisation, ICU-wide queries.",
    dependencies=[Depends(verify_token)],
)
def icu_ask(request: ICUAskRequest):
    _require_genai()

    try:
        from rag.qa_chain import answer_icu_question

        result = answer_icu_question(question=request.question)

        logger.info(
            "ICU RAG Q&A — '%s...' (%d docs)",
            request.question[:40], result.get("context_used", 0),
        )

        return {
            "question":     request.question,
            "answer":       result["answer"],
            "sources_used": result["context_used"],
            "sources":      result["sources"],
            "model":        settings.GROQ_MODEL_FAST,
        }

    except HTTPException:
        raise
    except Exception:
        logger.exception("ICU RAG Q&A error")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="ICU Q&A failed. Please try again.",
        )


@router.post(
    "/narrative/treatment",
    summary="LLM-generated clinical narrative for treatment comparison results",
    dependencies=[Depends(verify_token)],
)
def generate_treatment_narrative(request: NarrativeTreatmentRequest):
    _require_genai()

    try:
        from core.narrative_generator import generate_treatment_narrative as gen_narrative
        from core.confidence_gate import ConfidenceGateResult

        confidence = ConfidenceGateResult(
            confidence=request.confidence_level,
            clinical_action="Act" if request.confidence_level == "HIGH" else "Monitor",
            risk_uncertainty=request.risk_uncertainty,
            threshold_used=settings.MIN_CONFIDENCE_THRESHOLD,
            explanation="",
        )

        narrative = gen_narrative(
            patient_age=request.patient_age,
            sofa_proxy=request.sofa_proxy,
            ranked_treatments=request.ranked_treatments,
            confidence=confidence,
            trend_direction=request.trend_direction,
            condition=request.condition,
        )

        if not narrative:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Narrative generation failed.",
            )

        return {"narrative": narrative, "model": settings.GROQ_MODEL_PRIMARY}

    except HTTPException:
        raise
    except Exception:
        logger.exception("Treatment narrative generation error")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Narrative generation failed. Please try again.",
        )


@router.post(
    "/narrative/prognosis",
    summary="LLM-generated clinical narrative for prognosis results",
    dependencies=[Depends(verify_token)],
)
def generate_prognosis_narrative(request: NarrativePrognosisRequest):
    _require_genai()

    try:
        from core.narrative_generator import generate_prognosis_narrative as gen_narrative

        narrative = gen_narrative(
            patient_age=request.patient_age,
            sofa_proxy=request.sofa_proxy,
            severity_score=request.severity_score,
            risk_level=request.risk_level,
            condition=request.condition,
        )

        if not narrative:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Narrative generation failed.",
            )

        return {"narrative": narrative, "model": settings.GROQ_MODEL_PRIMARY}

    except HTTPException:
        raise
    except Exception:
        logger.exception("Prognosis narrative generation error")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Narrative generation failed.",
        )
