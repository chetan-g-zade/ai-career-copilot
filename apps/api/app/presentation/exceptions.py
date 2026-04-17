"""
Application exception hierarchy.

Domain and application exceptions are plain Python exceptions.
The global exception handler in middleware maps them to HTTP responses.

Hierarchy:
    AppException (base)
    ├── NotFoundError          → 404
    ├── ConflictError          → 409
    ├── ValidationError        → 422
    ├── AuthenticationError    → 401
    ├── AuthorizationError     → 403
    ├── RateLimitError         → 429
    ├── ExternalServiceError   → 502
    └── InternalError          → 500
"""

from __future__ import annotations


class AppException(Exception):
    """Base exception for all application errors."""

    status_code: int = 500
    error_code: str = "INTERNAL_ERROR"

    def __init__(
        self,
        message: str,
        error_code: str | None = None,
        details: dict | None = None,
    ) -> None:
        super().__init__(message)
        self.message = message
        if error_code:
            self.error_code = error_code
        self.details = details or {}


class NotFoundError(AppException):
    """Resource does not exist."""
    status_code = 404
    error_code = "NOT_FOUND"


class ConflictError(AppException):
    """Resource already exists or state conflict."""
    status_code = 409
    error_code = "CONFLICT"


class ValidationError(AppException):
    """Input data failed business-rule validation."""
    status_code = 422
    error_code = "VALIDATION_ERROR"


class AuthenticationError(AppException):
    """Invalid or missing credentials."""
    status_code = 401
    error_code = "AUTHENTICATION_REQUIRED"


class AuthorizationError(AppException):
    """Authenticated user lacks permission."""
    status_code = 403
    error_code = "FORBIDDEN"


class RateLimitError(AppException):
    """Too many requests from this client."""
    status_code = 429
    error_code = "RATE_LIMIT_EXCEEDED"


class ExternalServiceError(AppException):
    """Upstream/third-party service failure."""
    status_code = 502
    error_code = "EXTERNAL_SERVICE_ERROR"


class InternalError(AppException):
    """Unexpected internal error."""
    status_code = 500
    error_code = "INTERNAL_ERROR"
