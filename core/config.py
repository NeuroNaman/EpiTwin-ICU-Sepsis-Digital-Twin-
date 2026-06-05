"""
core/config.py
===============
Centralised application settings using pydantic-settings.
All configuration is read from environment variables / .env file.
"""

from __future__ import annotations

import os
import sys
from functools import lru_cache
from pathlib import Path

from pydantic import field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):

    model_config = SettingsConfigDict(
        env_file=BASE_DIR / ".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # ── Security ──────────────────────────────────────────────────────────────
    JWT_SECRET: str = ""
    ALGORITHM: str = "HS256"
    TOKEN_EXPIRE_MINUTES: int = 30

    # ── Database ──────────────────────────────────────────────────────────────
    DATABASE_URL: str = f"sqlite:///{BASE_DIR}/digital_twin.db"

    # ── CORS ──────────────────────────────────────────────────────────────────
    CORS_ORIGINS: list[str] = [
        "http://localhost:3000",
        "http://localhost:3001",
        "http://localhost:3002",
        "http://localhost:5173",
        "http://localhost:4173",
    ]


    # ── ML / Inference ────────────────────────────────────────────────────────
    MIN_CONFIDENCE_THRESHOLD: float = 0.15
    MC_DROPOUT_SAMPLES: int = 30
    SIMULATION_HORIZON_MONTHS: int = 6

    # ── Logging ───────────────────────────────────────────────────────────────
    LOG_LEVEL: str = "INFO"
    ENVIRONMENT: str = "development"

    # ── Rate Limiting ─────────────────────────────────────────────────────────
    RATE_LIMIT_DEFAULT: str = "60/minute"
    RATE_LIMIT_ML: str = "10/minute"
    RATE_LIMIT_AUTH: str = "5/minute"

    # ── Groq AI Configuration ─────────────────────────────────────────────────
    GROQ_API_KEY: str = ""
    GROQ_MODEL_PRIMARY: str = "llama-3.3-70b-versatile"
    GROQ_MODEL_FAST: str = "llama-3.1-8b-instant"
    RAG_PERSIST_DIR: str = "rag_store"
    GENAI_ENABLED: bool = True

    # ── Validators ────────────────────────────────────────────────────────────

    @field_validator("JWT_SECRET")
    @classmethod
    def jwt_secret_must_be_set(cls, v: str) -> str:
        import warnings
        env = os.environ.get("ENVIRONMENT", "development").lower()
        if not v:
            if env == "production":
                raise ValueError("JWT_SECRET is required in production.")
            warnings.warn(
                "\n\n  [SECURITY WARNING] JWT_SECRET is not set.\n"
                "  Using a dev-only secret — tokens are insecure.\n",
                stacklevel=2,
            )
            return "dev-insecure-secret-do-not-use-in-production"
        if len(v) < 32 and env != "development":
            raise ValueError(f"JWT_SECRET too short ({len(v)} chars). Use ≥ 32.")
        return v

    @field_validator("MIN_CONFIDENCE_THRESHOLD")
    @classmethod
    def threshold_in_range(cls, v: float) -> float:
        if not 0.0 < v < 1.0:
            raise ValueError(f"MIN_CONFIDENCE_THRESHOLD must be 0–1, got {v}")
        return v

    @field_validator("LOG_LEVEL")
    @classmethod
    def valid_log_level(cls, v: str) -> str:
        allowed = {"DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"}
        upper = v.upper()
        if upper not in allowed:
            raise ValueError(f"LOG_LEVEL must be one of {allowed}, got '{v}'")
        return upper

    @model_validator(mode="after")
    def warn_if_sqlite_in_production(self) -> "Settings":
        if self.ENVIRONMENT == "production" and self.DATABASE_URL.startswith("sqlite"):
            import warnings
            warnings.warn(
                "\n\n  [WARNING] SQLite is not recommended for production.\n",
                stacklevel=2,
            )
        return self

    # ── Convenience Properties ────────────────────────────────────────────────

    @property
    def is_production(self) -> bool:
        return self.ENVIRONMENT.lower() == "production"

    @property
    def is_development(self) -> bool:
        return self.ENVIRONMENT.lower() == "development"

    @property
    def sqlite_connect_args(self) -> dict:
        if self.DATABASE_URL.startswith("sqlite"):
            return {"check_same_thread": False}
        return {}

    @property
    def groq_available(self) -> bool:
        """True if Groq API key is set and GenAI is enabled."""
        return (
            self.GENAI_ENABLED
            and bool(self.GROQ_API_KEY)
            and self.GROQ_API_KEY not in ("your_groq_api_key_here", "")
        )


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
