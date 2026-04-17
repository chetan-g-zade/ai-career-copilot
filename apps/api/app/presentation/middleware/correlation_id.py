"""
Correlation ID Middleware.

Assigns a unique UUID to every HTTP request:
  1. Reads X-Correlation-ID from incoming request headers (if provided by upstream proxy).
  2. Generates a new UUID if not present.
  3. Binds the ID to structlog context vars → appears in every log line for this request.
  4. Adds X-Correlation-ID to the response headers for client-side tracing.
"""

from __future__ import annotations

import uuid

import structlog
from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from starlette.requests import Request
from starlette.responses import Response

CORRELATION_ID_HEADER = "X-Correlation-ID"


class CorrelationIdMiddleware(BaseHTTPMiddleware):
    async def dispatch(
        self,
        request: Request,
        call_next: RequestResponseEndpoint,
    ) -> Response:
        # Prefer client-supplied ID (from gateway/load-balancer), else generate
        correlation_id = (
            request.headers.get(CORRELATION_ID_HEADER) or str(uuid.uuid4())
        )

        # Bind to structlog context — visible in all log statements this request
        structlog.contextvars.clear_contextvars()
        structlog.contextvars.bind_contextvars(
            correlation_id=correlation_id,
            method=request.method,
            path=request.url.path,
        )

        response = await call_next(request)

        # Echo the ID back so clients can trace their request
        response.headers[CORRELATION_ID_HEADER] = correlation_id
        return response
