"""
Synchronous SQLAlchemy session for Celery tasks.

Celery workers are synchronous. We create a separate sync engine and
session factory here — do NOT import the async get_db from database.py
inside task functions.

Usage inside a task:
    with get_sync_db() as db:
        repo = SomeRepository(db)
        result = repo.query(...)
        db.commit()
"""

from __future__ import annotations

from collections.abc import Generator
from contextlib import contextmanager

from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from app.infrastructure.config import settings
from app.infrastructure.logging import get_logger

logger = get_logger(__name__)

# Convert asyncpg URL → psycopg2 URL for sync engine
_SYNC_URL = settings.database_url.replace(
    "postgresql+asyncpg://", "postgresql+psycopg2://"
)

_sync_engine = create_engine(
    _SYNC_URL,
    pool_size=5,
    max_overflow=10,
    pool_pre_ping=True,
    pool_recycle=1800,
)

_SyncSession = sessionmaker(
    bind=_sync_engine,
    autocommit=False,
    autoflush=False,
    expire_on_commit=False,
)


@contextmanager
def get_sync_db() -> Generator[Session, None, None]:
    """
    Context manager yielding a synchronous SQLAlchemy session.

    Usage:
        with get_sync_db() as db:
            user = db.query(User).filter_by(id=user_id).first()
            db.commit()
    """
    session = _SyncSession()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()
