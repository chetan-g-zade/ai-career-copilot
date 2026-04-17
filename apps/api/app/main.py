"""
AI Career Copilot — FastAPI Application Factory.

`create_app()` builds and returns the configured FastAPI instance.
`app` is the module-level instance imported by uvicorn.

Middleware stack (outermost → innermost):
    1. CorrelationIdMiddleware   — assigns X-Correlation-ID
    2. RateLimitMiddleware       — Redis sliding-window throttle
    3. CORSMiddleware            — cross-origin headers
    (FastAPI built-ins: GZip, TrustedHost)

Exception handlers:
    - AppException               → structured JSON (domain errors)
    - StarletteHTTPException     → structured JSON (routing/auth errors)
    - RequestValidationError     → structured 422 with field details
    - Exception (catch-all)      → 500, no leak in production

Lifespan:
    - startup:  configure logging, log startup banner
    - shutdown: close Redis connection pool
"""

from __future__ import annotations

from contextlib import asynccontextmanager
from collections.abc import AsyncGenerator

from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.infrastructure.config import settings
from app.infrastructure.logging import configure_logging, get_logger
from app.infrastructure.redis_client import close_redis_client
from app.presentation.exceptions import AppException
from app.presentation.middleware.correlation_id import CorrelationIdMiddleware
from app.presentation.middleware.error_handler import (
    app_exception_handler,
    http_exception_handler,
    unhandled_exception_handler,
    validation_exception_handler,
)
from app.presentation.middleware.rate_limit import RateLimitMiddleware
from app.presentation.routers import health
from app.presentation.routers import auth as auth_router
from app.presentation.routers import resume as resume_router
from app.presentation.routers import jobs as jobs_router
from app.presentation.routers import matches as matches_router

logger = get_logger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:  # noqa: ARG001
    """Application lifespan: startup and shutdown hooks."""
    # ── Startup ──────────────────────────────────────────────────
    configure_logging()
    logger.info(
        "application_starting",
        name=settings.app_name,
        version=settings.app_version,
        environment=settings.app_env,
        log_level=settings.log_level,
    )
    yield
    # ── Shutdown ─────────────────────────────────────────────────
    logger.info("application_shutting_down")
    await close_redis_client()
    logger.info("application_stopped")


def create_app() -> FastAPI:
    """
    Application factory.

    Returns a fully configured FastAPI instance. Called once at module
    load and also usable in tests to create isolated app instances.
    """
    app = FastAPI(
        title=settings.app_name,
        version=settings.app_version,
        description=(
            "AI-powered job search and career development platform. "
            "Upload your resume, get matched to jobs, and receive personalized guidance."
        ),
        docs_url="/docs" if not settings.is_production else None,
        redoc_url="/redoc" if not settings.is_production else None,
        openapi_url="/openapi.json" if not settings.is_production else None,
        lifespan=lifespan,
    )

    # ── Middleware ────────────────────────────────────────────────
    # Order matters: added last = executes first for requests
    app.add_middleware(GZipMiddleware, minimum_size=1000)

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
        expose_headers=["X-Correlation-ID", "X-RateLimit-Limit", "X-RateLimit-Remaining"],
    )

    app.add_middleware(RateLimitMiddleware)
    app.add_middleware(CorrelationIdMiddleware)

    # ── Exception Handlers ────────────────────────────────────────
    app.add_exception_handler(AppException, app_exception_handler)  # type: ignore[arg-type]
    app.add_exception_handler(StarletteHTTPException, http_exception_handler)  # type: ignore[arg-type]
    app.add_exception_handler(RequestValidationError, validation_exception_handler)  # type: ignore[arg-type]
    app.add_exception_handler(Exception, unhandled_exception_handler)

    # ── Routers ───────────────────────────────────────────────────
    # Health endpoints at root level (no /api/v1 prefix)
    app.include_router(health.router)

    # Auth
    app.include_router(auth_router.router)

    # Resumes
    app.include_router(resume_router.router)

    # Jobs
    app.include_router(jobs_router.router)

    # Matches
    app.include_router(matches_router.router)

    # Future routers — added in later phases:
    # app.include_router(resume_router, prefix="/api/v1")
    # app.include_router(resume_router, prefix="/api/v1")
    # app.include_router(jobs_router, prefix="/api/v1")

    return app


# Module-level application instance
app: FastAPI = create_app()
