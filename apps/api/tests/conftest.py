"""
Pytest configuration and shared fixtures.

Fixtures:
    app         — FastAPI test application instance
    client      — AsyncClient bound to the test app
    db          — AsyncSession connected to test DB (rolled back after each test)
    redis       — Real Redis client (uses DB 15 to avoid polluting dev data)
"""

from __future__ import annotations

from collections.abc import AsyncGenerator

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

from app.infrastructure.config import settings
from app.infrastructure.database import Base, get_db
from app.infrastructure.logging import configure_logging
from app.main import create_app

# ── Test database URL (same DB, separate session management) ─────────────────
TEST_DATABASE_URL = settings.database_url

configure_logging()


@pytest.fixture(scope="session")
def anyio_backend() -> str:
    return "asyncio"


# ── Database fixtures ─────────────────────────────────────────────────────────
@pytest_asyncio.fixture(scope="session")
async def test_engine():
    """Create test engine with NullPool (no connection reuse between tests)."""
    engine = create_async_engine(TEST_DATABASE_URL, poolclass=NullPool)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield engine
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
    await engine.dispose()


@pytest_asyncio.fixture
async def db(test_engine) -> AsyncGenerator[AsyncSession, None]:
    """
    Yield an AsyncSession that is rolled back after each test.
    Ensures test isolation without truncating tables.
    """
    TestSessionFactory = async_sessionmaker(
        bind=test_engine,
        class_=AsyncSession,
        expire_on_commit=False,
        autocommit=False,
        autoflush=False,
    )
    async with TestSessionFactory() as session:
        yield session
        await session.rollback()


# ── App / HTTP client fixtures ────────────────────────────────────────────────
@pytest_asyncio.fixture
async def app_instance(db: AsyncSession):
    """Create app with DB dependency overridden to use test session."""
    application = create_app()

    async def override_get_db() -> AsyncGenerator[AsyncSession, None]:
        yield db

    application.dependency_overrides[get_db] = override_get_db
    return application


@pytest_asyncio.fixture
async def client(app_instance) -> AsyncGenerator[AsyncClient, None]:
    """Async HTTP test client."""
    async with AsyncClient(
        transport=ASGITransport(app=app_instance),
        base_url="http://test",
    ) as ac:
        yield ac
