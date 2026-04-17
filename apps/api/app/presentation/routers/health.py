"""
Health check endpoints.

GET /health    — liveness probe (is the process running?)
GET /readiness — readiness probe (can it serve traffic? checks DB + Redis)

Used by Docker healthchecks, Kubernetes probes, and load balancers.
"""

from __future__ import annotations

import time
from datetime import UTC, datetime

from fastapi import APIRouter
from pydantic import BaseModel

from app.infrastructure.config import settings
from app.infrastructure.database import check_database_health
from app.infrastructure.logging import get_logger
from app.infrastructure.redis_client import check_redis_health

router = APIRouter(tags=["Health"])
logger = get_logger(__name__)

# Record startup time for uptime calculation
_START_TIME = time.monotonic()


class HealthResponse(BaseModel):
    status: str
    service: str
    version: str
    environment: str
    timestamp: str


class DependencyStatus(BaseModel):
    healthy: bool
    latency_ms: float | None = None
    error: str | None = None


class ReadinessResponse(BaseModel):
    status: str               # "ready" | "degraded" | "unavailable"
    service: str
    version: str
    uptime_seconds: float
    timestamp: str
    dependencies: dict[str, DependencyStatus]


@router.get(
    "/health",
    response_model=HealthResponse,
    summary="Liveness probe",
    description="Returns 200 if the process is alive. No dependency checks.",
)
async def health() -> HealthResponse:
    return HealthResponse(
        status="ok",
        service=settings.app_name,
        version=settings.app_version,
        environment=settings.app_env,
        timestamp=datetime.now(UTC).isoformat(),
    )


@router.get(
    "/readiness",
    response_model=ReadinessResponse,
    summary="Readiness probe",
    description="Returns 200 only if DB and Redis are reachable.",
)
async def readiness() -> ReadinessResponse:
    uptime = time.monotonic() - _START_TIME
    deps: dict[str, DependencyStatus] = {}

    # --- Check PostgreSQL ---
    t0 = time.monotonic()
    db_ok = await check_database_health()
    deps["postgres"] = DependencyStatus(
        healthy=db_ok,
        latency_ms=round((time.monotonic() - t0) * 1000, 2),
        error=None if db_ok else "Connection failed",
    )

    # --- Check Redis ---
    t0 = time.monotonic()
    redis_ok = await check_redis_health()
    deps["redis"] = DependencyStatus(
        healthy=redis_ok,
        latency_ms=round((time.monotonic() - t0) * 1000, 2),
        error=None if redis_ok else "Ping failed",
    )

    all_healthy = all(d.healthy for d in deps.values())
    status = "ready" if all_healthy else "degraded"

    if not all_healthy:
        logger.warning("readiness_check_degraded", dependencies={k: v.model_dump() for k, v in deps.items()})

    return ReadinessResponse(
        status=status,
        service=settings.app_name,
        version=settings.app_version,
        uptime_seconds=round(uptime, 2),
        timestamp=datetime.now(UTC).isoformat(),
        dependencies=deps,
    )
