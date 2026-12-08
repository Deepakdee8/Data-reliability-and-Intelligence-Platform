"""Correlation ID propagation middleware."""

from __future__ import annotations

import uuid

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import Response

from connectedops.core.logging import correlation_id_var


class CorrelationIdMiddleware(BaseHTTPMiddleware):
    """Ensure every request carries and returns a stable X-Correlation-ID header."""

    async def dispatch(self, request: Request, call_next) -> Response:
        corr_id = request.headers.get("X-Correlation-ID") or f"corr-{uuid.uuid4().hex[:12]}"
        token = correlation_id_var.set(corr_id)
        request.state.correlation_id = corr_id
        try:
            response = await call_next(request)
            response.headers["X-Correlation-ID"] = corr_id
            return response
        finally:
            correlation_id_var.reset(token)
