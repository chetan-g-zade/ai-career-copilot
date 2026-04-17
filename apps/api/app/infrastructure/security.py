"""
Security utilities.

Responsibilities:
  - Password hashing and verification (bcrypt via passlib)
  - JWT access token creation and decoding
  - Refresh token generation (opaque UUID stored in Redis)
  - Token denylist check (Redis, for logout)

Nothing here touches the database. Pure crypto + Redis operations.
"""

from __future__ import annotations

import uuid
from datetime import UTC, datetime, timedelta

from jose import JWTError, jwt
from passlib.context import CryptContext

from app.infrastructure.config import settings
from app.infrastructure.logging import get_logger
from app.infrastructure.redis_client import get_redis_client

logger = get_logger(__name__)

# ── Password hashing ──────────────────────────────────────────────────────────
_pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

# Redis key prefixes
_REFRESH_TOKEN_PREFIX = "refresh_token:"
_DENYLIST_PREFIX = "token_denylist:"


def hash_password(plain_password: str) -> str:
    """Return bcrypt hash of the given password."""
    return _pwd_context.hash(plain_password)


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Return True if plain_password matches the stored hash."""
    return _pwd_context.verify(plain_password, hashed_password)


# ── JWT access tokens ─────────────────────────────────────────────────────────

def create_access_token(
    subject: str,           # typically str(user.id)
    extra_claims: dict | None = None,
) -> str:
    """
    Create a signed JWT access token.

    Claims:
        sub  — user UUID (string)
        iat  — issued at
        exp  — expiry (settings.access_token_expire_minutes from now)
        type — "access" (prevents refresh tokens being used as access tokens)
        + any extra_claims (e.g. role)
    """
    now = datetime.now(UTC)
    expire = now + timedelta(minutes=settings.access_token_expire_minutes)

    payload: dict = {
        "sub": subject,
        "iat": now,
        "exp": expire,
        "type": "access",
        **(extra_claims or {}),
    }
    return jwt.encode(payload, settings.secret_key, algorithm=settings.algorithm)


def decode_access_token(token: str) -> dict:
    """
    Decode and validate a JWT access token.

    Raises:
        JWTError — if token is invalid, expired, or tampered.
    """
    payload = jwt.decode(
        token,
        settings.secret_key,
        algorithms=[settings.algorithm],
    )
    if payload.get("type") != "access":
        raise JWTError("Token type mismatch — expected access token")
    return payload


# ── Refresh tokens (opaque, Redis-backed) ────────────────────────────────────

async def create_refresh_token(user_id: str) -> str:
    """
    Generate an opaque refresh token and store it in Redis.

    Token is a UUID — not a JWT. The mapping:
        Redis key:   refresh_token:{token}
        Redis value: user_id (string)
        TTL:         settings.refresh_token_expire_days * 86400 seconds
    """
    token = str(uuid.uuid4())
    redis = get_redis_client()
    ttl = settings.refresh_token_expire_days * 86400
    await redis.set(f"{_REFRESH_TOKEN_PREFIX}{token}", user_id, ex=ttl)
    return token


async def validate_refresh_token(token: str) -> str | None:
    """
    Look up a refresh token in Redis.

    Returns the user_id string if valid, None if expired/not found.
    Does NOT consume (rotate) the token — caller must handle rotation.
    """
    redis = get_redis_client()
    user_id: str | None = await redis.get(f"{_REFRESH_TOKEN_PREFIX}{token}")
    return user_id


async def revoke_refresh_token(token: str) -> None:
    """Delete a refresh token from Redis (logout / rotation)."""
    redis = get_redis_client()
    await redis.delete(f"{_REFRESH_TOKEN_PREFIX}{token}")


# ── Access token denylist (logout) ────────────────────────────────────────────

async def denylist_access_token(token: str, expires_at: datetime) -> None:
    """
    Add an access token to the Redis denylist.

    TTL is set to the token's remaining lifetime so the key auto-expires
    when the token would have expired anyway — no cleanup needed.
    """
    redis = get_redis_client()
    remaining = expires_at - datetime.now(UTC)
    ttl = max(int(remaining.total_seconds()), 1)
    await redis.set(f"{_DENYLIST_PREFIX}{token}", "1", ex=ttl)


async def is_token_denylisted(token: str) -> bool:
    """Return True if this access token has been invalidated (logged out)."""
    redis = get_redis_client()
    result = await redis.exists(f"{_DENYLIST_PREFIX}{token}")
    return bool(result)
