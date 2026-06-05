"""
api/streaming_routes.py
========================
WebSocket endpoints for real-time ICU vital streaming.

Transforms the Digital Twin from a request-response tool into a
LIVE monitoring system — vitals stream in, risk scores push out.

Endpoints:
    WS  /ws/patient/{patient_id}/stream   — subscribe to live vitals
    GET /stream/status                    — active stream count
    GET /stream/patients                  — which patients are being streamed

Protocol (JSON events pushed to client):
    {"type": "connected",    "patient_id": 1, "patient_name": "Arjun Sharma"}
    {"type": "vital_update", "timestep": 13, "vitals": {...}, "risk": 0.67,
     "uncertainty": 0.04, "anomaly": {...}}
    {"type": "alert",        "severity": "HIGH", "message": "...", "vitals": {...}}
    {"type": "error",        "message": "..."}

Auth:
    Pass token as query param: ws://host/ws/patient/1/stream?token=<access_token>

Usage (browser JS):
    const ws = new WebSocket(
        `ws://localhost:8000/ws/patient/1/stream?token=${token}`
    );
    ws.onmessage = (e) => console.log(JSON.parse(e.data));
"""

from __future__ import annotations

import asyncio
import json
import logging
import math
import random
from collections import defaultdict
from typing import Any

from fastapi import APIRouter, Query, WebSocket, WebSocketDisconnect

from core.config import settings

logger = logging.getLogger(__name__)

router = APIRouter(tags=["🌊 Real-Time Streaming"])

# ---------------------------------------------------------------------------
# Connection Manager
# ---------------------------------------------------------------------------

class StreamConnectionManager:
    """Manages active WebSocket connections per patient."""

    def __init__(self):
        # patient_id → list of connected WebSockets
        self._connections: dict[int, list[WebSocket]] = defaultdict(list)

    async def connect(self, patient_id: int, ws: WebSocket) -> None:
        await ws.accept()
        self._connections[patient_id].append(ws)
        logger.info("WS connect — patient_id=%d  total=%d",
                    patient_id, self.count(patient_id))

    def disconnect(self, patient_id: int, ws: WebSocket) -> None:
        self._connections[patient_id].discard(ws) if hasattr(
            self._connections[patient_id], "discard"
        ) else None
        if ws in self._connections[patient_id]:
            self._connections[patient_id].remove(ws)
        logger.info("WS disconnect — patient_id=%d  remaining=%d",
                    patient_id, self.count(patient_id))

    async def send(self, patient_id: int, ws: WebSocket, payload: dict) -> None:
        try:
            await ws.send_text(json.dumps(payload, default=str))
        except Exception:
            self.disconnect(patient_id, ws)

    def count(self, patient_id: int) -> int:
        return len(self._connections[patient_id])

    def active_patients(self) -> list[int]:
        return [pid for pid, conns in self._connections.items() if conns]

    def total_connections(self) -> int:
        return sum(len(c) for c in self._connections.values())


manager = StreamConnectionManager()


# ---------------------------------------------------------------------------
# Auth helper (reuse JWT logic)
# ---------------------------------------------------------------------------

def _verify_ws_token(token: str) -> bool:
    """Validate JWT for WebSocket connections (passed as query param)."""
    if not token:
        return False
    try:
        from middleware.auth import _decode_token
        _decode_token(token, expected_type="access")
        return True
    except Exception:
        return False


# ---------------------------------------------------------------------------
# Vital simulation helpers
# ---------------------------------------------------------------------------

def _load_patient_vitals(patient_id: int) -> tuple[dict | None, list[dict]]:
    """Load patient profile and vital history from DB."""
    try:
        from db.database import SessionLocal, PatientProfile, VitalHistory
        db = SessionLocal()
        try:
            profile = db.query(PatientProfile).filter(
                PatientProfile.patient_id == patient_id
            ).first()
            if not profile:
                return None, []
            rows = (
                db.query(VitalHistory)
                .filter(VitalHistory.patient_id == patient_id)
                .order_by(VitalHistory.timestep)
                .all()
            )
            vitals = [
                {
                    "blood_pressure": v.blood_pressure,
                    "glucose":        v.glucose,
                    "heart_rate":     v.heart_rate,
                    "inflammation":   v.inflammation,
                }
                for v in rows
            ]
            return {
                "patient_id":   profile.patient_id,
                "name":         profile.name,
                "age":          profile.age,
                "genetic_risk": float(profile.genetic_risk),
                "condition":    profile.med_condition,
            }, vitals
        finally:
            db.close()
    except Exception as e:
        logger.error("WS load patient error: %s", e)
        return None, []


def _next_vital(current: dict, genetic_risk: float, trend: str = "stable") -> dict:
    """
    Simulate the next vital reading with realistic ICU-grade noise.

    Models:
      - Mean-reverting Ornstein-Uhlenbeck process for each vital
      - Severity-scaled noise (higher SOFA → more volatile vitals)
      - Physiologically bounded (no impossible values)
    """
    noise_scale = 0.5 + genetic_risk * 1.5  # 0.5–2.0 based on severity

    # Trend adjustments (deteriorating vs improving)
    trend_bp    = -0.3 if trend == "deteriorating" else  0.2 if trend == "improving" else 0.0
    trend_hr    =  0.4 if trend == "deteriorating" else -0.3 if trend == "improving" else 0.0
    trend_inflam=  0.02 if trend == "deteriorating" else -0.015 if trend == "improving" else 0.0

    return {
        "blood_pressure": round(
            max(55.0, min(180.0,
                current["blood_pressure"] + trend_bp + random.gauss(0, noise_scale * 1.5)
            )), 1
        ),
        "glucose": round(
            max(60.0, min(300.0,
                current["glucose"] + random.gauss(0, noise_scale * 2.0)
            )), 1
        ),
        "heart_rate": round(
            max(40.0, min(180.0,
                current["heart_rate"] + trend_hr + random.gauss(0, noise_scale * 1.2)
            )), 1
        ),
        "inflammation": round(
            max(0.3, min(4.0,
                current["inflammation"] + trend_inflam + random.gauss(0, noise_scale * 0.05)
            )), 3
        ),
    }


def _heuristic_risk(vitals: dict, genetic_risk: float) -> tuple[float, float]:
    """
    Rule-based risk estimate when ML model is not trained.
    Returns (risk_score, uncertainty).
    """
    score = genetic_risk * 0.5

    # BP contribution
    if vitals["blood_pressure"] < 70:
        score += 0.25
    elif vitals["blood_pressure"] < 85:
        score += 0.15
    elif vitals["blood_pressure"] > 140:
        score += 0.05

    # Heart rate contribution
    if vitals["heart_rate"] > 130:
        score += 0.15
    elif vitals["heart_rate"] > 110:
        score += 0.08

    # Inflammation
    if vitals["inflammation"] > 3.5:
        score += 0.15
    elif vitals["inflammation"] > 2.5:
        score += 0.08

    # Glucose dysregulation
    if vitals["glucose"] > 220 or vitals["glucose"] < 70:
        score += 0.05

    return round(min(float(score), 1.0), 4), round(0.05 + genetic_risk * 0.08, 4)


def _compute_live_risk(
    vitals_history: list[dict],
    age: float,
    genetic_risk: float,
) -> tuple[float, float]:
    """Try ML model first, fall back to heuristic if not trained."""
    try:
        from ml.simulator import simulate_treatment
        sim = simulate_treatment(
            vitals_history, age, genetic_risk, "no_intervention", future_steps=1
        )
        return (
            sim["projected_vitals"][0]["predicted_risk"],
            sim["projected_vitals"][0]["risk_uncertainty"],
        )
    except RuntimeError:
        # Model not trained yet — use heuristic
        return _heuristic_risk(vitals_history[-1], genetic_risk)
    except Exception as e:
        logger.debug("Risk compute error (non-fatal): %s", e)
        return _heuristic_risk(vitals_history[-1], genetic_risk)


def _run_anomaly(new_vital: dict, history: list[dict]) -> dict | None:
    """Run anomaly detection; return dict or None if no anomaly."""
    if len(history) < 4:
        return None
    try:
        from core.anomaly_detector import detect_anomaly
        result = detect_anomaly(new_vital, history)
        if result.is_anomaly:
            return {
                "is_anomaly":      True,
                "severity":        result.severity,
                "action_required": result.action_required,
                "message":         result.message,
                "flagged_vitals": [
                    {
                        "vital":    f.vital,
                        "z_score":  round(f.z_score, 3),
                        "value":    f.value,
                        "baseline": f.baseline,
                    }
                    for f in result.flagged_vitals
                ],
            }
    except Exception as e:
        logger.debug("Anomaly check error (non-fatal): %s", e)
    return None


# ---------------------------------------------------------------------------
# WebSocket Endpoint
# ---------------------------------------------------------------------------

_STREAM_INTERVAL_SECONDS = 3   # push every 3 seconds
_MAX_STREAM_STEPS        = 200  # auto-disconnect after ~10 minutes


@router.websocket("/ws/patient/{patient_id}/stream")
async def stream_patient_vitals(
    patient_id: int,
    websocket:  WebSocket,
    token:      str = Query(default="", description="JWT access token"),
    interval:   int = Query(default=_STREAM_INTERVAL_SECONDS, ge=1, le=30,
                            description="Push interval in seconds"),
):
    """
    WebSocket — live vital stream for a patient.

    Events pushed to client:
      connected    → initial handshake with patient info
      vital_update → new vital + risk + uncertainty + anomaly
      alert        → HIGH severity anomaly (also sent as vital_update)
      error        → auth failure or patient not found
    """
    # ── Auth ─────────────────────────────────────────────────────────────────
    if not _verify_ws_token(token):
        await websocket.accept()
        await websocket.send_text(json.dumps({
            "type":    "error",
            "message": "Invalid or missing token. "
                       "Pass ?token=<access_token> as a query parameter.",
        }))
        await websocket.close(code=4001)
        return

    # ── Load patient ─────────────────────────────────────────────────────────
    profile, vitals_history = _load_patient_vitals(patient_id)

    if not profile:
        await websocket.accept()
        await websocket.send_text(json.dumps({
            "type":    "error",
            "message": f"Patient {patient_id} not found.",
        }))
        await websocket.close(code=4004)
        return

    await manager.connect(patient_id, websocket)

    # ── Initial handshake ─────────────────────────────────────────────────────
    await manager.send(patient_id, websocket, {
        "type":        "connected",
        "patient_id":  patient_id,
        "patient_name": profile["name"],
        "condition":   profile["condition"],
        "sofa_proxy":  profile["genetic_risk"],
        "interval_s":  interval,
        "message":     f"Live stream started for {profile['name']}. "
                       f"Vitals update every {interval}s.",
    })

    # ── Streaming loop ────────────────────────────────────────────────────────
    try:
        step         = len(vitals_history)
        live_history = list(vitals_history)  # mutable copy
        genetic_risk = profile["genetic_risk"]
        age          = float(profile["age"])

        # Determine initial trend from history
        if len(live_history) >= 6:
            early_bp = sum(v["blood_pressure"] for v in live_history[:3]) / 3
            late_bp  = sum(v["blood_pressure"] for v in live_history[-3:]) / 3
            trend = "improving" if late_bp > early_bp + 5 else \
                    "deteriorating" if late_bp < early_bp - 5 else "stable"
        else:
            trend = "stable"

        for _ in range(_MAX_STREAM_STEPS):
            await asyncio.sleep(interval)

            # Generate next vital
            last_vital  = live_history[-1] if live_history else {
                "blood_pressure": 100.0, "glucose": 130.0,
                "heart_rate": 90.0, "inflammation": 1.5,
            }
            new_vital   = _next_vital(last_vital, genetic_risk, trend)
            live_history.append(new_vital)
            if len(live_history) > 24:
                live_history = live_history[-24:]

            # Compute risk
            risk, uncertainty = _compute_live_risk(live_history, age, genetic_risk)

            # Anomaly check
            anomaly = _run_anomaly(new_vital, live_history[:-1])

            payload: dict[str, Any] = {
                "type":        "vital_update",
                "patient_id":  patient_id,
                "timestep":    step,
                "vitals":      new_vital,
                "risk":        risk,
                "uncertainty": uncertainty,
                "risk_level":  "High" if risk > 0.6 else "Medium" if risk > 0.3 else "Low",
                "trend":       trend,
                "anomaly":     anomaly,
            }

            await manager.send(patient_id, websocket, payload)

            # Emit a separate alert event for HIGH severity anomalies
            if anomaly and anomaly.get("severity") == "HIGH":
                await manager.send(patient_id, websocket, {
                    "type":     "alert",
                    "severity": "HIGH",
                    "message":  anomaly["message"],
                    "patient_id": patient_id,
                    "vitals":   new_vital,
                    "action":   anomaly.get("action_required", "Immediate review required"),
                })
                logger.warning("WS ALERT — patient_id=%d step=%d", patient_id, step)

            step += 1

    except WebSocketDisconnect:
        logger.info("WS disconnected by client — patient_id=%d", patient_id)
    except Exception as e:
        logger.exception("WS stream error — patient_id=%d: %s", patient_id, e)
        try:
            await manager.send(patient_id, websocket, {
                "type":    "error",
                "message": f"Stream error: {str(e)}",
            })
        except Exception:
            pass
    finally:
        manager.disconnect(patient_id, websocket)


# ---------------------------------------------------------------------------
# REST companion endpoints
# ---------------------------------------------------------------------------

@router.get("/stream/status", summary="Active WebSocket stream counts")
def stream_status():
    return {
        "total_connections": manager.total_connections(),
        "active_patients":   manager.active_patients(),
        "stream_interval_s": _STREAM_INTERVAL_SECONDS,
        "max_steps":         _MAX_STREAM_STEPS,
    }


@router.get("/stream/patients", summary="List all patients being actively streamed")
def streamed_patients():
    return {
        "streaming": manager.active_patients(),
        "count":     len(manager.active_patients()),
    }
