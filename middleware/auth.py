"""
middleware/auth.py
==================
JWT authentication middleware for the Digital Twin API.

Fixes applied:
  - Bug #3:  Refresh token accepted in request body (not query param) to
             prevent leakage via server logs, browser history, proxy logs.
  - Bug #14: Timing attack closed — _DUMMY_HASH is ALWAYS passed to
             verify_password for unknown usernames so response time is
             identical whether the username exists or not.
  - Passwords are bcrypt-hashed — never stored in plaintext.
  - JWT_SECRET imported from core.config — never hardcoded here.
"""

from __future__ import annotations

import logging
import bcrypt
from datetime import datetime, timedelta, timezone

from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer, OAuth2PasswordRequestForm
from jose import JWTError, jwt
from pydantic import BaseModel

from core.config import settings

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Password Hashing — using bcrypt directly (no passlib to avoid version clash)
# ---------------------------------------------------------------------------

def hash_password(plain: str) -> str:
    return bcrypt.hashpw(plain.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


def verify_password(plain: str, hashed: str) -> bool:
    try:
        return bcrypt.checkpw(plain.encode("utf-8"), hashed.encode("utf-8"))
    except Exception:
        return False


# Pre-computed at import time — used for timing-safe dummy verification
_DUMMY_HASH: str = hash_password("__dummy__X1!")


# ---------------------------------------------------------------------------
# Demo Users (replace with DB lookup in production)
# ---------------------------------------------------------------------------

DEMO_USERS: dict[str, str] = {
    "doctor": hash_password("password123"),
    "admin":  hash_password("adminpass"),
}



# ---------------------------------------------------------------------------
# Schemas
# ---------------------------------------------------------------------------

class TokenResponse(BaseModel):
    access_token:  str
    refresh_token: str
    token_type:    str
    expires_in:    int
    username:      str


class TokenData(BaseModel):
    username:   str | None = None
    token_type: str        = "access"


class RefreshRequest(BaseModel):
    """
    Refresh token in request body — NOT as a query parameter.
    Prevents token from appearing in server logs / browser history.
    """
    refresh_token: str


# ---------------------------------------------------------------------------
# OAuth2 Scheme
# ---------------------------------------------------------------------------

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/auth/login")


# ---------------------------------------------------------------------------
# Token Creation
# ---------------------------------------------------------------------------

def _create_token(username: str, token_type: str, expires_in: timedelta) -> str:
    expire  = datetime.now(timezone.utc) + expires_in
    payload = {"sub": username, "type": token_type, "exp": expire}
    return jwt.encode(payload, settings.JWT_SECRET, algorithm=settings.ALGORITHM)


def create_access_token(username: str) -> str:
    return _create_token(
        username, "access",
        timedelta(minutes=settings.TOKEN_EXPIRE_MINUTES),
    )


def create_refresh_token(username: str) -> str:
    return _create_token(username, "refresh", timedelta(days=7))


# ---------------------------------------------------------------------------
# Token Verification
# ---------------------------------------------------------------------------

def _decode_token(token: str, expected_type: str) -> str:
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Token expired or invalid — please login again",
        headers={"WWW-Authenticate": "Bearer"},
    )
    try:
        payload  = jwt.decode(token, settings.JWT_SECRET, algorithms=[settings.ALGORITHM])
        username = payload.get("sub")
        ttype    = payload.get("type")

        if username is None or ttype != expected_type:
            raise credentials_exception

        return username
    except JWTError as exc:
        raise credentials_exception from exc


def verify_token(token: str = Depends(oauth2_scheme)) -> str:
    """FastAPI dependency — validates Bearer access token on every protected request."""
    return _decode_token(token, expected_type="access")


# ---------------------------------------------------------------------------
# Login & Refresh
# ---------------------------------------------------------------------------

def login_user(form: OAuth2PasswordRequestForm) -> TokenResponse:
    """
    Validate credentials and return signed access + refresh token pair.

    Bug #14 fix: verify_password is ALWAYS called — even for unknown usernames.
    For unknown usernames, we verify against _DUMMY_HASH to normalise timing.
    """
    stored_hash = DEMO_USERS.get(form.username, _DUMMY_HASH)
    password_ok = verify_password(form.password, stored_hash)

    if form.username not in DEMO_USERS or not password_ok:
        logger.warning("Failed login attempt for username: '%s'", form.username)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect username or password",
            headers={"WWW-Authenticate": "Bearer"},
        )

    logger.info("Successful login for user: '%s'", form.username)

    return TokenResponse(
        access_token  = create_access_token(form.username),
        refresh_token = create_refresh_token(form.username),
        token_type    = "bearer",
        expires_in    = settings.TOKEN_EXPIRE_MINUTES * 60,
        username      = form.username,
    )


def refresh_access_token(body: RefreshRequest) -> TokenResponse:
    """
    Issue a new access + refresh token pair using a valid refresh token.
    Bug #3 fix: token travels in POST body, never in URL query string.
    """
    username = _decode_token(body.refresh_token, expected_type="refresh")
    logger.info("Token refreshed for user: '%s'", username)

    return TokenResponse(
        access_token  = create_access_token(username),
        refresh_token = create_refresh_token(username),
        token_type    = "bearer",
        expires_in    = settings.TOKEN_EXPIRE_MINUTES * 60,
        username      = username,
    )
