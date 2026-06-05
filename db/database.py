"""
db/database.py
===============
SQLAlchemy engine, session factory, ORM models, and DB initialisation.

Fixes applied:
  - Bug #11: echo=settings.is_development and False always evaluated to False.
             Fixed to echo=settings.LOG_LEVEL == "DEBUG" — SQL logging activates
             correctly when LOG_LEVEL=DEBUG, stays off for INFO/WARNING/ERROR.
  - declarative_base() replaced with DeclarativeBase (SQLAlchemy 2.0).
  - datetime.utcnow replaced with datetime.now(timezone.utc).
  - PRESET_PATIENTS moved to db/seeds.py (single responsibility).
"""

from __future__ import annotations

import logging
from datetime import datetime, timezone

from sqlalchemy import (
    Column, DateTime, Float, ForeignKey,
    Index, Integer, String, Text, create_engine,
)
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker, relationship

from core.config import settings

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Engine & Session
# ---------------------------------------------------------------------------

engine = create_engine(
    settings.DATABASE_URL,
    connect_args=settings.sqlite_connect_args,
    pool_pre_ping=True,
    # Bug #11 fix: was `settings.is_development and False` (always False).
    # Now correctly shows SQL only when LOG_LEVEL=DEBUG.
    echo=settings.LOG_LEVEL == "DEBUG",
)

SessionLocal = sessionmaker(
    autocommit=False,
    autoflush=False,
    bind=engine,
)


# ---------------------------------------------------------------------------
# Declarative Base (SQLAlchemy 2.0)
# ---------------------------------------------------------------------------

class Base(DeclarativeBase):
    pass


# ---------------------------------------------------------------------------
# ORM Models
# ---------------------------------------------------------------------------

class PatientProfile(Base):
    """One row per ICU patient — demographics and clinical profile."""
    __tablename__ = "patient_profiles"

    id            = Column(Integer, primary_key=True, index=True)
    patient_id    = Column(Integer, unique=True, index=True, nullable=False)
    name          = Column(String,  nullable=False)
    age           = Column(Integer, nullable=False)
    gender        = Column(String(1))
    med_condition = Column(String)
    weight        = Column(Float)
    height        = Column(Float)
    genetic_risk  = Column(Float, default=0.5, nullable=False)  # SOFA severity proxy
    created_at    = Column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    vitals             = relationship("VitalHistory",     back_populates="patient", cascade="all, delete-orphan")
    prognosis_logs     = relationship("PrognosisLog",     back_populates="patient")
    simulation_results = relationship("SimulationResult", back_populates="patient")


class VitalHistory(Base):
    """12 rows per patient — one per timestep (ICU hourly window)."""
    __tablename__ = "vital_history"

    id             = Column(Integer, primary_key=True, index=True)
    patient_id     = Column(
        Integer,
        ForeignKey("patient_profiles.patient_id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    timestep       = Column(Integer, nullable=False)
    blood_pressure = Column(Float,   nullable=False)
    glucose        = Column(Float,   nullable=False)
    heart_rate     = Column(Float,   nullable=False)
    inflammation   = Column(Float,   nullable=False)

    patient = relationship("PatientProfile", back_populates="vitals")

    __table_args__ = (
        Index("ix_vital_patient_timestep", "patient_id", "timestep"),
    )


class PrognosisLog(Base):
    """Audit log — every prognosis request recorded here."""
    __tablename__ = "prognosis_logs"

    id             = Column(Integer, primary_key=True, index=True)
    patient_id     = Column(
        Integer,
        ForeignKey("patient_profiles.patient_id", ondelete="SET NULL"),
        nullable=True,
    )
    severity_score = Column(Float,  nullable=False)
    risk_level     = Column(String, nullable=False)
    interpretation = Column(Text)
    months_of_data = Column(Integer)
    created_at     = Column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    patient = relationship("PatientProfile", back_populates="prognosis_logs")


class SimulationResult(Base):
    """Stores the outcome of every treatment comparison run."""
    __tablename__ = "simulation_results"

    id                 = Column(Integer, primary_key=True, index=True)
    patient_id         = Column(
        Integer,
        ForeignKey("patient_profiles.patient_id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    best_treatment     = Column(String, nullable=False)
    baseline_severity  = Column(Float)
    projected_severity = Column(Float)
    improvement        = Column(Float)
    final_score        = Column(Float)
    full_results       = Column(Text)
    created_at         = Column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    patient = relationship("PatientProfile", back_populates="simulation_results")


# ---------------------------------------------------------------------------
# Database Initialisation
# ---------------------------------------------------------------------------

def init_db() -> None:
    """
    Create all tables and seed patient data on first run.
    Safe to call on every startup — seeds only if tables are empty.
    Called once from main.py lifespan context.
    """
    logger.info("Initialising database at: %s", settings.DATABASE_URL)
    Base.metadata.create_all(bind=engine)

    db: Session = SessionLocal()
    try:
        from db.seeds import run_seeds
        run_seeds(db)
        logger.info("Database ready.")
    except Exception:
        logger.exception("Error during database seeding")
        raise
    finally:
        db.close()


# ---------------------------------------------------------------------------
# FastAPI Dependency
# ---------------------------------------------------------------------------

def get_db():
    """
    FastAPI dependency — yields a database session per request.

    Usage:
        @router.get("/example")
        def example(db: Session = Depends(get_db)):
            ...
    """
    db: Session = SessionLocal()
    try:
        yield db
    finally:
        db.close()
