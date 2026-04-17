"""
Rate Limiting Middleware — Redis sliding-window algorithm.

Limits: N requests per IP per time window.
On breach: returns 429 with Retry-After header.

Config keys (from settings):
    rate_limit_enabled          toggle
    rate_limit_requests         max requests per window
    rate_limit_window_seconds   window size in seconds

Redis key pattern:  rate_limit:{ip}
"""

from __future__ import annotations

import time

from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from starlette.requests import Request
from starlette.responses import JSONResponse, Response

from app.infrastructure.config import settings
from app.infrastructure.logging import get_logger
from app.infrastructure.redis_client import get_redis_client

logger = get_logger(__name__)

# Paths exempt from rate limiting
_EXEMPT_PATHS = {"/health", "/readiness", "/docs", "/openapi.json", "/redoc"}


class RateLimitMiddleware(BaseHTTPMiddleware):
    async def dispatch(
        self,
        request: Request,
        call_next: RequestResponseEndpoint,
    ) -> Response:
        if not settings.rate_limit_enabled:
            return await call_next(request)

        if request.url.path in _EXEMPT_PATHS:
            return await call_next(request)

        client_ip = self._get_client_ip(request)
        key = f"rate_limit:{client_ip}"
        window = settings.rate_limit_window_seconds
        max_requests = settings.rate_limit_requests

        try:
            redis = get_redis_client()
            current = await redis.incr(key)
            if current == 1:
                # First request in this window — set expiry
                await redis.expire(key, window)

            remaining = max(0, max_requests - current)
            ttl = await redis.ttl(key)

            if current > max_requests:
                logger.warning(
                    "rate_limit_exceeded",
                    client_ip=client_ip,
                    path=request.url.path,
                    count=current,
                )
                return JSONResponse(
                    status_code=429,
                    content={
                        "error": "RATE_LIMIT_EXCEEDED",
                        "message": "Too many requests. Please slow down.",
                        "retry_after": ttl,
                    },
                    headers={
                        "Retry-After": str(ttl),
                        "X-RateLimit-Limit": str(max_requests),
                        "X-RateLimit-Remaining": "0",
                        "X-RateLimit-Reset": str(int(time.time()) + ttl),
                    },
                )

        except Exception as exc:
            # Redis failure → fail open (don't block legitimate traffic)
            logger.error("rate_limit_redis_error", error=str(exc))

        response = await call_next(request)

        # Add rate limit headers to every successful response
        try:
            response.headers["X-RateLimit-Limit"] = str(max_requests)
            response.headers["X-RateLimit-Remaining"] = str(remaining)  # type: ignore[possibly-undefined]
        except Exception:
            pass

        return response

    @staticmethod
    def _get_client_ip(request: Request) -> str:
        """Extract real client IP, respecting reverse-proxy headers."""
        forwarded_for = request.headers.get("X-Forwarded-For")
        if forwarded_for:
            return forwarded_for.split(",")[0].strip()
        if request.client:
            return request.client.host
        return "unknown"
