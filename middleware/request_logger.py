"""
middleware/request_logger.py
=============================
Structured request logging middleware for the Digital Twin API.

Logs every request with: method, path, status code, duration (ms), client IP.
Skips /health, /, /favicon.ico to avoid log noise from uptime monitors.
"""

from __future__ import annotations

import logging
import time

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import Response

logger = logging.getLogger("api.access")

_SKIP_PATHS = {"/health", "/", "/favicon.ico"}


class RequestLoggerMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next) -> Response:
        if request.url.path in _SKIP_PATHS:
            return await call_next(request)

        start    = time.perf_counter()
        response = await call_next(request)
        duration = round((time.perf_counter() - start) * 1000, 2)

        client_ip = request.client.host if request.client else "unknown"

        logger.info(
            "%s %s %d %.2fms %s",
            request.method,
            request.url.path,
            response.status_code,
            duration,
            client_ip,
        )
        return response
