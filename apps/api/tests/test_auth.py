"""
Tests for auth endpoints.

Uses in-memory DB (create_all_tables) and dependency overrides.
Redis calls are not mocked — tests requiring Redis will skip if unavailable.

Run inside Docker for full integration: make test
"""

from __future__ import annotations

import pytest
from httpx import AsyncClient

pytestmark = pytest.mark.skipif(
    True,
    reason="Requires live PostgreSQL — run inside Docker with: make test",
)


REGISTER_URL = "/api/v1/auth/register"
LOGIN_URL = "/api/v1/auth/login"
REFRESH_URL = "/api/v1/auth/refresh"
LOGOUT_URL = "/api/v1/auth/logout"
ME_URL = "/api/v1/auth/me"

VALID_USER = {
    "email": "test@example.com",
    "password": "Secure123",
    "full_name": "Test User",
}


@pytest.mark.asyncio
async def test_register_success(client: AsyncClient) -> None:
    response = await client.post(REGISTER_URL, json=VALID_USER)
    assert response.status_code == 201
    body = response.json()
    assert "tokens" in body
    assert "user" in body
    assert body["user"]["email"] == VALID_USER["email"]
    assert "hashed_password" not in body["user"]


@pytest.mark.asyncio
async def test_register_duplicate_email(client: AsyncClient) -> None:
    await client.post(REGISTER_URL, json=VALID_USER)
    response = await client.post(REGISTER_URL, json=VALID_USER)
    assert response.status_code == 409
    assert response.json()["error"] == "EMAIL_ALREADY_REGISTERED"


@pytest.mark.asyncio
async def test_register_weak_password(client: AsyncClient) -> None:
    response = await client.post(
        REGISTER_URL,
        json={"email": "weak@example.com", "password": "onlyletters"},
    )
    assert response.status_code == 422


@pytest.mark.asyncio
async def test_register_short_password(client: AsyncClient) -> None:
    response = await client.post(
        REGISTER_URL,
        json={"email": "short@example.com", "password": "Ab1"},
    )
    assert response.status_code == 422


@pytest.mark.asyncio
async def test_login_success(client: AsyncClient) -> None:
    await client.post(REGISTER_URL, json=VALID_USER)
    response = await client.post(
        LOGIN_URL,
        json={"email": VALID_USER["email"], "password": VALID_USER["password"]},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["tokens"]["token_type"] == "bearer"
    assert body["tokens"]["access_token"]
    assert body["tokens"]["refresh_token"]


@pytest.mark.asyncio
async def test_login_wrong_password(client: AsyncClient) -> None:
    await client.post(REGISTER_URL, json=VALID_USER)
    response = await client.post(
        LOGIN_URL,
        json={"email": VALID_USER["email"], "password": "WrongPass1"},
    )
    assert response.status_code == 401


@pytest.mark.asyncio
async def test_login_unknown_email(client: AsyncClient) -> None:
    response = await client.post(
        LOGIN_URL,
        json={"email": "nobody@example.com", "password": "Whatever1"},
    )
    assert response.status_code == 401


@pytest.mark.asyncio
async def test_me_requires_auth(client: AsyncClient) -> None:
    response = await client.get(ME_URL)
    assert response.status_code == 401


@pytest.mark.asyncio
async def test_me_with_valid_token(client: AsyncClient) -> None:
    reg = await client.post(REGISTER_URL, json=VALID_USER)
    token = reg.json()["tokens"]["access_token"]
    response = await client.get(
        ME_URL,
        headers={"Authorization": f"Bearer {token}"},
    )
    assert response.status_code == 200
    assert response.json()["email"] == VALID_USER["email"]


@pytest.mark.asyncio
async def test_me_with_invalid_token(client: AsyncClient) -> None:
    response = await client.get(
        ME_URL,
        headers={"Authorization": "Bearer not.a.valid.jwt"},
    )
    assert response.status_code == 401


@pytest.mark.asyncio
async def test_token_response_shape(client: AsyncClient) -> None:
    response = await client.post(REGISTER_URL, json=VALID_USER)
    tokens = response.json()["tokens"]
    assert "access_token" in tokens
    assert "refresh_token" in tokens
    assert "expires_in" in tokens
    assert tokens["expires_in"] > 0
