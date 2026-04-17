"""
Database engine, session factory, and Base declarative class.

All models import Base from here:
    from app.infrastructure.database import Base

All routes/services use the `get_db` dependency:
    async def my_route(db: AsyncSession = Depends(get_db)):
        ...
"""

from __future__ import annotations

from collections.abc import AsyncGenerator
from typing import Any

from sqlalchemy import event, text
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.orm import DeclarativeBase, MappedColumn
from sqlalchemy.pool import NullPool

from app.infrastructure.config import settings
from app.infrastructure.logging import get_logger

logger = get_logger(__name__)


class Base(DeclarativeBase):
    """
    Declarative base for all ORM models.

    Subclass this to create a model:
        class User(Base):
            __tablename__ = "users"
            ...
    """
    pass


def _build_engine(testing: bool = False) -> AsyncEngine:
    """
    Create the async SQLAlchemy engine.

    Uses NullPool for tests to avoid connection reuse issues with pytest-asyncio.
    """
    kwargs: dict[str, Any] = {
        "echo": settings.database_echo,
        "future": True,
    }

    if testing:
        kwargs["poolclass"] = NullPool
    else:
        kwargs["pool_size"] = settings.database_pool_size
        kwargs["max_overflow"] = settings.database_max_overflow
        kwargs["pool_timeout"] = settings.database_pool_timeout
        kwargs["pool_pre_ping"] = True       # detect stale connections
        kwargs["pool_recycle"] = 1800        # recycle connections every 30 min

    return create_async_engine(settings.database_url, **kwargs)


# Module-level engine and session factory
engine: AsyncEngine = _build_engine()

AsyncSessionFactory: async_sessionmaker[AsyncSession] = async_sessionmaker(
    bind=engine,
    class_=AsyncSession,
    expire_on_commit=False,
    autocommit=False,
    autoflush=False,
)


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    """
    FastAPI dependency that yields an AsyncSession.

    Rolls back on exception, always closes the session.

    Usage:
        @router.get("/items")
        async def list_items(db: AsyncSession = Depends(get_db)):
            ...
    """
    async with AsyncSessionFactory() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise
        finally:
            await session.close()


async def check_database_health() -> bool:
    """
    Probe the database with a lightweight query.
    Used by the /readiness health endpoint.
    """
    try:
        async with AsyncSessionFactory() as session:
            await session.execute(text("SELECT 1"))
        return True
    except Exception as exc:
        logger.warning("database_health_check_failed", error=str(exc))
        return False


async def create_all_tables() -> None:
    """
    Create all tables defined in Base.metadata.
    Only used for testing — production uses Alembic migrations.
    """
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)


async def drop_all_tables() -> None:
    """Drop all tables. Test teardown only."""
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
