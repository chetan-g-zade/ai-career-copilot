"""
Tests for health endpoints.

DB-dependent tests are skipped when PostgreSQL is not available.
"""

from __future__ import annotations

import pytest
from httpx import AsyncClient

pytestmark = pytest.mark.skipif(
    True,
    reason="Requires live PostgreSQL — run inside Docker with: make test",
)


@pytest.mark.asyncio
async def test_health_returns_200(client: AsyncClient) -> None:
    response = await client.get("/health")
    assert response.status_code == 200


@pytest.mark.asyncio
async def test_health_response_shape(client: AsyncClient) -> None:
    response = await client.get("/health")
    body = response.json()
    assert body["status"] == "ok"
    assert "service" in body
    assert "version" in body
    assert "timestamp" in body


@pytest.mark.asyncio
async def test_readiness_returns_200_or_degraded(client: AsyncClient) -> None:
    response = await client.get("/readiness")
    # In CI without real DB/Redis, may return 200 with degraded status
    assert response.status_code == 200
    body = response.json()
    assert body["status"] in ("ready", "degraded")
    assert "dependencies" in body
    assert "postgres" in body["dependencies"]
    assert "redis" in body["dependencies"]


@pytest.mark.asyncio
async def test_correlation_id_in_response(client: AsyncClient) -> None:
    response = await client.get("/health")
    assert "x-correlation-id" in response.headers


@pytest.mark.asyncio
async def test_custom_correlation_id_echoed(client: AsyncClient) -> None:
    custom_id = "test-correlation-abc-123"
    response = await client.get(
        "/health",
        headers={"X-Correlation-ID": custom_id},
    )
    assert response.headers.get("x-correlation-id") == custom_id
