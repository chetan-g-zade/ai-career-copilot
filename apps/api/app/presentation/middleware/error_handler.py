"""
Global Error Handler.

Catches all unhandled exceptions and converts them to structured
JSON error responses. Ensures no stack traces leak to clients in production.

Response format:
    {
        "error": "ERROR_CODE",
        "message": "Human-readable message",
        "details": {},           // optional extra info
        "correlation_id": "..."  // from context vars
    }
"""

from __future__ import annotations

import structlog
from fastapi import Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.infrastructure.config import settings
from app.infrastructure.logging import get_logger
from app.presentation.exceptions import AppException

logger = get_logger(__name__)


def _error_response(
    status_code: int,
    error_code: str,
    message: str,
    details: dict | None = None,
) -> JSONResponse:
    """Build a consistent error response body."""
    ctx = structlog.contextvars.get_contextvars()
    body: dict = {
        "error": error_code,
        "message": message,
        "correlation_id": ctx.get("correlation_id"),
    }
    if details:
        body["details"] = details
    return JSONResponse(status_code=status_code, content=body)


async def app_exception_handler(request: Request, exc: AppException) -> JSONResponse:  # noqa: ARG001
    """Handle domain/application exceptions."""
    if exc.status_code >= 500:
        logger.error(
            "app_exception",
            error_code=exc.error_code,
            message=exc.message,
            details=exc.details,
            exc_info=exc,
        )
    else:
        logger.warning(
            "app_exception",
            error_code=exc.error_code,
            message=exc.message,
            status_code=exc.status_code,
        )
    return _error_response(exc.status_code, exc.error_code, exc.message, exc.details)


async def http_exception_handler(
    request: Request,  # noqa: ARG001
    exc: StarletteHTTPException,
) -> JSONResponse:
    """Handle standard HTTP exceptions (e.g. 404 from routing)."""
    error_codes = {
        400: "BAD_REQUEST",
        401: "AUTHENTICATION_REQUIRED",
        403: "FORBIDDEN",
        404: "NOT_FOUND",
        405: "METHOD_NOT_ALLOWED",
        422: "VALIDATION_ERROR",
        429: "RATE_LIMIT_EXCEEDED",
        500: "INTERNAL_ERROR",
        502: "BAD_GATEWAY",
        503: "SERVICE_UNAVAILABLE",
    }
    error_code = error_codes.get(exc.status_code, "HTTP_ERROR")
    logger.warning("http_exception", status_code=exc.status_code, detail=exc.detail)
    return _error_response(exc.status_code, error_code, str(exc.detail))


async def validation_exception_handler(
    request: Request,  # noqa: ARG001
    exc: RequestValidationError,
) -> JSONResponse:
    """Handle Pydantic/FastAPI request validation errors → structured 422."""
    errors = []
    for error in exc.errors():
        errors.append({
            "field": ".".join(str(loc) for loc in error["loc"]),
            "message": error["msg"],
            "type": error["type"],
        })
    logger.warning("validation_error", errors=errors)
    return _error_response(
        status_code=422,
        error_code="VALIDATION_ERROR",
        message="Request validation failed.",
        details={"errors": errors},
    )


async def unhandled_exception_handler(
    request: Request,  # noqa: ARG001
    exc: Exception,
) -> JSONResponse:
    """Catch-all for unexpected errors. Never expose internals in production."""
    logger.exception("unhandled_exception", exc_info=exc)
    message = (
        str(exc) if settings.is_development
        else "An unexpected error occurred. Please try again later."
    )
    return _error_response(500, "INTERNAL_ERROR", message)
