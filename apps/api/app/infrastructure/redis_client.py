"""
Redis client wrapper.

Provides a module-level async Redis client and a FastAPI dependency.
The client is lazily connected and reuses a single connection pool.

Usage in routes:
    async def my_route(redis: Redis = Depends(get_redis)):
        await redis.set("key", "value", ex=60)
        value = await redis.get("key")

Usage in services (direct import):
    from app.infrastructure.redis_client import redis_client
    await redis_client.get("key")
"""

from __future__ import annotations

from collections.abc import AsyncGenerator

import redis.asyncio as aioredis
from redis.asyncio import Redis
from redis.exceptions import RedisError

from app.infrastructure.config import settings
from app.infrastructure.logging import get_logger

logger = get_logger(__name__)

# Module-level client — created once, reused across requests
_redis_client: Redis | None = None


def get_redis_client() -> Redis:
    """Return (or create) the module-level Redis client."""
    global _redis_client  # noqa: PLW0603
    if _redis_client is None:
        _redis_client = aioredis.from_url(
            settings.redis_url,
            encoding="utf-8",
            decode_responses=True,
            max_connections=20,
            socket_connect_timeout=5,
            socket_timeout=5,
            retry_on_timeout=True,
        )
        logger.info("redis_client_created", url=settings.redis_url)
    return _redis_client


async def close_redis_client() -> None:
    """Close the Redis connection pool. Called on app shutdown."""
    global _redis_client  # noqa: PLW0603
    if _redis_client is not None:
        await _redis_client.aclose()
        _redis_client = None
        logger.info("redis_client_closed")


async def check_redis_health() -> bool:
    """
    Ping Redis to verify connectivity.
    Used by the /readiness health endpoint.
    """
    try:
        client = get_redis_client()
        result = await client.ping()
        return result is True
    except RedisError as exc:
        logger.warning("redis_health_check_failed", error=str(exc))
        return False


# Convenience alias for direct imports
redis_client: Redis = get_redis_client()


async def get_redis() -> AsyncGenerator[Redis, None]:
    """
    FastAPI dependency that yields the Redis client.

    Does NOT create a new connection per request — yields the shared
    module-level client from the connection pool.
    """
    client = get_redis_client()
    try:
        yield client
    except RedisError as exc:
        logger.error("redis_dependency_error", error=str(exc))
        raise
