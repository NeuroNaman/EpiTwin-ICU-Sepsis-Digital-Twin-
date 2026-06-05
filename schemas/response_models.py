"""
schemas/response_models.py
===========================
Shared Pydantic schemas used across all API route files.
Updated for ICU Sepsis use case — all vitals use ICU-appropriate ranges.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field


# ---------------------------------------------------------------------------
# Vital Reading — ICU clinical range validators
# ---------------------------------------------------------------------------

class VitalReading(BaseModel):
    """A single timestep of ICU patient vitals with validated clinical ranges."""

    blood_pressure: float = Field(
        ..., gt=50, lt=250, example=88.0,
        description="Systolic blood pressure (mmHg). ICU range: 50–250.",
    )
    glucose: float = Field(
        ..., gt=40, lt=500, example=168.0,
        description="Blood glucose (mg/dL). ICU range: 40–500.",
    )
    heart_rate: float = Field(
        ..., gt=30, lt=200, example=118.0,
        description="Heart rate (bpm). ICU range: 30–200.",
    )
    inflammation: float = Field(
        ..., gt=0, lt=10, example=3.6,
        description="WBC / inflammation marker (scaled units). ICU range: 0–10.",
    )


# ---------------------------------------------------------------------------
# Request Schemas
# ---------------------------------------------------------------------------

class PatientVitalsRequest(BaseModel):
    """Standard request body for prognosis, simulation, and comparison endpoints."""
    patient_id:     int | None         = Field(
        None, example=1,
        description="DB patient ID (1–10 for preset ICU sepsis patients). "
                    "If omitted, population averages are used.",
    )
    vitals_history: list[VitalReading] = Field(
        default=[],
        description="ICU timestep vital readings. If empty and patient_id is set, "
                    "vitals are auto-fetched from the database.",
    )


class SimulationRequest(PatientVitalsRequest):
    """Extends the standard request with a specific treatment to simulate."""
    treatment: str = Field(
        ..., example="antibiotics",
        description="Treatment key from /patient/treatments — one of: "
                    "antibiotics, iv_fluids, vasopressors, no_intervention",
    )


class SecondOpinionRequest(PatientVitalsRequest):
    """Request body for the second opinion / override endpoint."""
    doctor_chosen_treatment: str = Field(
        ..., example="vasopressors",
        description="The ICU intervention the clinician wants to use instead of the AI recommendation.",
    )


# ---------------------------------------------------------------------------
# Shared sub-schemas
# ---------------------------------------------------------------------------

class ProjectedVital(BaseModel):
    blood_pressure:   float
    glucose:          float
    heart_rate:       float
    inflammation:     float
    std_dev_bp:       float
    std_dev_glucose:  float
    predicted_risk:   float
    risk_uncertainty: float


class TreatmentSummary(BaseModel):
    key:  str
    name: str


# ---------------------------------------------------------------------------
# Treatment Comparison Response Schemas
# ---------------------------------------------------------------------------

class TreatmentListResponse(BaseModel):
    total:      int
    treatments: list[TreatmentSummary]


class RankedTreatmentsResponse(BaseModel):
    total_treatments:  int
    best_treatment:    str
    best_display_name: str
    months_of_data:    int
    saved_to_db:       bool
    ranked_treatments: list[dict[str, Any]]


class QuickVerdictResponse(BaseModel):
    recommended_treatment: str
    display_name:          str
    baseline_risk:         float
    projected_risk:        float
    absolute_improvement:  float
    percent_improvement:   float
    uncertainty:           float
    summary:               str


class SimulationRecord(BaseModel):
    id:                 int
    patient_id:         int | None
    best_treatment:     str
    display_name:       str
    baseline_severity:  float | None
    projected_severity: float | None
    improvement:        float | None
    timestamp:          datetime | None


class SimulationHistoryResponse(BaseModel):
    total:       int
    simulations: list[SimulationRecord]


# ---------------------------------------------------------------------------
# Auth Schemas
# ---------------------------------------------------------------------------

class TokenResponse(BaseModel):
    access_token:  str
    refresh_token: str
    token_type:    str
    expires_in:    int
    username:      str


# ---------------------------------------------------------------------------
# Prognosis / Patient Schemas
# ---------------------------------------------------------------------------

class PrognosisResponse(BaseModel):
    severity_score:  float
    risk_level:      str
    interpretation:  str
    months_of_data:  int
    horizon_months:  int
    saved_to_db:     bool


class PatientSummary(BaseModel):
    patient_id:    int
    name:          str
    age:           int
    gender:        str
    med_condition: str
    genetic_risk:  float


# ---------------------------------------------------------------------------
# Anomaly Detection Schemas
# ---------------------------------------------------------------------------

class VitalAnomaly(BaseModel):
    vital:    str   = Field(..., description="Name of the flagged vital")
    z_score:  float = Field(..., description="Z-score relative to patient baseline")
    value:    float = Field(..., description="The incoming value that triggered the flag")
    baseline: float = Field(..., description="Patient's personal mean for this vital")


class AnomalyDetectionResult(BaseModel):
    is_anomaly:      bool
    severity:        str              = Field(..., description="none | mild | moderate | severe")
    flagged_vitals:  list[VitalAnomaly]
    message:         str
    action_required: bool


# ---------------------------------------------------------------------------
# Vital Trend Analysis Schemas
# ---------------------------------------------------------------------------

class VitalTrend(BaseModel):
    vital:           str
    direction:       str   = Field(..., description="improving | worsening | stable")
    rate_per_month:  float = Field(..., description="Mean change per timestep (signed)")
    acceleration:    float = Field(..., description="Change in rate — positive = worsening faster")


class TrendAnalysisResult(BaseModel):
    overall_direction: str              = Field(..., description="improving | worsening | stable | mixed")
    trends:            list[VitalTrend]
    summary:           str


# ---------------------------------------------------------------------------
# Confidence Gate Schemas
# ---------------------------------------------------------------------------

class ConfidenceGateResult(BaseModel):
    confidence:       str   = Field(..., description="HIGH | MEDIUM | LOW")
    clinical_action:  str   = Field(..., description="Act | Monitor | Order More Tests")
    risk_uncertainty: float
    threshold_used:   float
    explanation:      str


# ---------------------------------------------------------------------------
# Explainability Schemas
# ---------------------------------------------------------------------------

class FeatureImportance(BaseModel):
    feature:       str
    importance:    float
    direction:     str   = Field(..., description="increases_risk | decreases_risk | neutral")
    plain_english: str


class ExplainabilityResult(BaseModel):
    recommended_treatment:  str
    top_factors:            list[FeatureImportance]
    genetic_impact_summary: str
    plain_english_summary:  str


# ---------------------------------------------------------------------------
# Second Opinion Schemas
# ---------------------------------------------------------------------------

class SecondOpinionResponse(BaseModel):
    recommended_treatment:    str
    recommended_display_name: str
    doctor_choice:            str
    doctor_choice_display:    str
    risk_if_recommended:      float
    risk_if_overridden:       float
    absolute_risk_increase:   float
    percent_worse:            float
    is_override_dangerous:    bool
    confidence_gate:          ConfidenceGateResult
    plain_english_summary:    str


# ---------------------------------------------------------------------------
# Health Check Schema
# ---------------------------------------------------------------------------

class HealthCheckResponse(BaseModel):
    status:      str
    database:    str
    ml_model:    str
    environment: str
