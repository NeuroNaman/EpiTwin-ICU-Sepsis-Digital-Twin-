"""
main.py
========
FastAPI application entry point for the Digital Twin — ICU Sepsis AI System.

v3.0.0: Multi-layer AI system combining:
    - LSTM Digital Twin for vital trajectory simulation
    - Clinical AI Agent (Groq + Llama 3.3 + ReAct pattern)
    - RAG Q&A over patient clinical history (ChromaDB + sentence-transformers)
    - LLM-generated clinical narratives
    - SHAP-based explainability
    - MC Dropout uncertainty quantification
    - Anomaly detection + trend analysis
    - Second opinion override cost analysis
"""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, HTTPException, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.openapi.utils import get_openapi
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.orm import Session

from api.comparison_routes import router as cmp_router
from api.counterfactual_routes import router as cf_router
from api.genai_routes import router as genai_router
from api.second_opinion_routes import router as so_router
from api.simulation_routes import router as sim_router
from api.streaming_routes import router as stream_router
from api.subphenotype_routes import router as phenotype_router
from api.tft_routes import router as tft_router
from core.config import settings
from db.database import get_db, init_db
from middleware.auth import (
    RefreshRequest,
    TokenResponse,
    login_user,
    refresh_access_token,
    verify_token,
)
from middleware.request_logger import RequestLoggerMiddleware
from schemas.response_models import HealthCheckResponse

logging.basicConfig(
    level=getattr(logging, settings.LOG_LEVEL, logging.INFO),
    format="%(asctime)s  %(levelname)-8s  %(name)s  %(message)s",
    datefmt="%H:%M:%S",
)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("Starting Digital Twin — ICU Sepsis AI System v4.0.0 (env=%s)", settings.ENVIRONMENT)
    logger.info(
        "GenAI: %s | Model: %s",
        "ENABLED" if settings.groq_available else "DISABLED — set GROQ_API_KEY in .env",
        settings.GROQ_MODEL_PRIMARY if settings.groq_available else "N/A",
    )
    from pathlib import Path
    lstm_ready = (Path("models") / "lstm_model.keras").exists()
    tft_ready  = (Path("models") / "tft_model.keras").exists()
    logger.info(
        "LSTM: %s | TFT: %s",
        "✅ Ready" if lstm_ready else "❌ Not trained (run: python -m ml.train)",
        "✅ Ready" if tft_ready  else "❌ Not trained (run: python -m ml.train_tft)",
    )
    init_db()
    yield
    logger.info("Shutting down Digital Twin API.")


app = FastAPI(
    title="Digital Twin — ICU Sepsis AI System",
    version="4.0.0",
    description="ML + GenAI + TFT clinical decision support for ICU sepsis management.",
    contact={"name": "Digital Twin Research Team"},
    lifespan=lifespan,
)

app.add_middleware(RequestLoggerMiddleware)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


def custom_openapi():
    if app.openapi_schema:
        return app.openapi_schema

    schema = get_openapi(
        title="Digital Twin — ICU Sepsis AI System",
        version="3.0.0",
        description="""
## Digital Twin ML + GenAI Backend

An AI system for ICU sepsis intervention planning combining:
- **Digital Twin LSTM** — projects vital trajectories under different interventions  
- **MC Dropout** — quantifies uncertainty in every prediction  
- **Clinical AI Agent** — autonomous multi-step clinical reasoning (Groq + Llama 3.3)  
- **RAG Q&A** — natural language queries over patient clinical history (ChromaDB)  
- **Clinical Narratives** — LLM-generated summaries of ML model output  
- **SHAP Explainability** — feature importance for every recommendation  
- **Anomaly Detection** — real-time personal-baseline z-score alerting  
- **Second Opinion** — quantifies clinical cost of overriding AI  

### Authentication
1. Call **POST /auth/login** to get your access token
2. Click **Authorize** and enter: `doctor` / `password123`

### Demo Credentials
- `doctor` / `password123`  
- `admin` / `adminpass`

### Endpoint Groups
- **/patient** — Prognosis, simulation, patient profiles, observations
- **/compare** — Rank treatments, quick verdict, history
- **/second-opinion** — Quantify clinical cost of overriding AI
- **/explain** — SHAP-based feature importance
- **/genai** — Clinical Agent, RAG Q\u0026A, Narratives
- **/tft** — Temporal Fusion Transformer simulation + interpretable attention maps
- **/counterfactual** — "What if we had acted earlier?" analysis
- **/phenotype** — Sepsis subphenotyping (α/β/γ/δ classification + treatment personalisation)
- **/stream** — WebSocket real-time vital monitoring status
- **/auth** — Login and token refresh
- **/health** — System health check
        """,
        routes=app.routes,
    )

    schema["components"]["securitySchemes"] = {
        "OAuth2PasswordBearer": {
            "type": "oauth2",
            "flows": {"password": {"tokenUrl": "/auth/login", "scopes": {}}},
        }
    }
    for path in schema["paths"].values():
        for method in path.values():
            method["security"] = [{"OAuth2PasswordBearer": []}]

    app.openapi_schema = schema
    return app.openapi_schema


app.openapi = custom_openapi

# ---------------------------------------------------------------------------
# Routers
# ---------------------------------------------------------------------------

app.include_router(sim_router,      dependencies=[Depends(verify_token)])
app.include_router(cmp_router,      dependencies=[Depends(verify_token)])
app.include_router(so_router,       dependencies=[Depends(verify_token)])
app.include_router(genai_router)    # auth handled per-endpoint inside genai_routes

# ── New v4 routers ────────────────────────────────────────────────────────
app.include_router(stream_router)   # WS auth is inside the endpoint (token query param)
app.include_router(tft_router)      # TFT model + interpretable attention
app.include_router(cf_router)       # Counterfactual "what if" reasoning
app.include_router(phenotype_router)  # Sepsis subphenotyping α/β/γ/δ


# ---------------------------------------------------------------------------
# Auth Endpoints (public)
# ---------------------------------------------------------------------------

@app.post(
    "/auth/login",
    response_model=TokenResponse,
    tags=["Authentication"],
    summary="Login and get access + refresh tokens",
)
def login(form: OAuth2PasswordRequestForm = Depends()):
    return login_user(form)


@app.post(
    "/auth/refresh",
    response_model=TokenResponse,
    tags=["Authentication"],
    summary="Get a new access token using your refresh token",
)
def refresh(body: RefreshRequest):
    return refresh_access_token(body)


# ---------------------------------------------------------------------------
# Explainability
# ---------------------------------------------------------------------------

@app.get(
    "/explain/patient/{patient_id}",
    tags=["Explainability"],
    summary="SHAP-based explanation of why a treatment was recommended",
    description=(
        "Computes SHAP feature importances using the trained LSTM model and "
        "a real ICU patient background dataset. Returns top-3 clinical factors "
        "with sepsis-specific plain-English interpretations."
    ),
    dependencies=[Depends(verify_token)],
)
def explain_patient_recommendation(
    patient_id: int,
    db: Session = Depends(get_db),
):
    from db.database import PatientProfile, VitalHistory
    from core.explainer import explain_recommendation
    from core.scoring import score_and_rank

    try:
        profile = db.query(PatientProfile).filter(
            PatientProfile.patient_id == patient_id
        ).first()

        if not profile:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Patient {patient_id} not found.",
            )

        vitals_rows = (
            db.query(VitalHistory)
            .filter(VitalHistory.patient_id == patient_id)
            .order_by(VitalHistory.timestep)
            .all()
        )

        if len(vitals_rows) < 3:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=f"Patient {patient_id} has insufficient vital history ({len(vitals_rows)} readings, need ≥ 3).",
            )

        vitals = [
            {
                "blood_pressure": v.blood_pressure,
                "glucose":        v.glucose,
                "heart_rate":     v.heart_rate,
                "inflammation":   v.inflammation,
            }
            for v in vitals_rows
        ]

        ranked      = score_and_rank(vitals, age=float(profile.age), genetic_risk=float(profile.genetic_risk))
        best        = ranked[0]["treatment"]
        explanation = explain_recommendation(vitals, float(profile.age), float(profile.genetic_risk), best)
        return explanation

    except HTTPException:
        raise
    except Exception:
        logger.exception("Explanation error for patient %d", patient_id)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Explanation failed. Ensure the model is trained and SHAP is installed.",
        )


# ---------------------------------------------------------------------------
# Health Check
# ---------------------------------------------------------------------------

@app.get(
    "/health",
    tags=["Health Check"],
    response_model=HealthCheckResponse,
    summary="Deep health check — DB, ML model, GenAI, and RAG status",
)
def health_check(db: Session = Depends(get_db)) -> HealthCheckResponse:
    import sqlalchemy
    from pathlib import Path

    db_status = "ok"
    try:
        db.execute(sqlalchemy.text("SELECT 1"))
    except Exception:
        logger.exception("Health check DB error")
        db_status = "error"

    model_path = Path(__file__).resolve().parent / "models" / "lstm_model.keras"
    ml_status  = "ok" if model_path.exists() else "not_trained — run: python -m ml.train"

    return HealthCheckResponse(
        status      = "ok" if db_status == "ok" else "degraded",
        database    = db_status,
        ml_model    = ml_status,
        environment = settings.ENVIRONMENT,
    )


@app.get("/", tags=["Health Check"], summary="API status and feature availability")
def root():
    return {
        "status":        "online",
        "version":       "3.0.0",
        "system":        "Digital Twin — ICU Sepsis AI System",
        "docs":          "/docs",
        "redoc":         "/redoc",
        "health":        "/health",
        "login":         "POST /auth/login",
        "genai_status":  "GET /genai/status",
        "genai":         "enabled" if settings.groq_available else "disabled — add GROQ_API_KEY to .env",
        "demo_credentials": {
            "doctor":  "password123",
            "admin":   "adminpass",
        },
    }
