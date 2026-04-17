"""
Celery task: run AI job matching for a specific user.

Triggered automatically after a resume is successfully uploaded and parsed.
Also runnable manually for re-scoring.

Usage:
    run_match_for_user_task.delay(str(user_id))
"""

from __future__ import annotations

import asyncio
import uuid

from app.infrastructure.celery.celery_app import celery_app
from app.infrastructure.logging import get_logger

logger = get_logger(__name__)


@celery_app.task(
    name="app.infrastructure.celery.tasks.matching.run_match_for_user_task",
    bind=True,
    max_retries=2,
    default_retry_delay=300,   # 5 minutes between retries
    autoretry_for=(Exception,),
    retry_backoff=True,
)
def run_match_for_user_task(self, user_id_str: str) -> dict:  # noqa: ANN001
    """
    Run the full job-matching pipeline for a user in the background.

    Args:
        user_id_str: String UUID of the user.

    Returns summary dict with scored/skipped counts.
    """
    logger.info("run_match_task_started", user_id=user_id_str)

    try:
        result = asyncio.run(_run_matching(user_id_str))
        logger.info(
            "run_match_task_completed",
            user_id=user_id_str,
            scored=result["scored"],
            top_score=result["top_score"],
        )
        return result
    except Exception as exc:
        logger.error(
            "run_match_task_failed",
            user_id=user_id_str,
            error=str(exc),
            exc_info=True,
        )
        raise


async def _run_matching(user_id_str: str) -> dict:
    """Async helper — creates its own DB session and runs scoring."""
    from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
    from app.infrastructure.config import settings
    from app.application.match.service import MatchService

    user_id = uuid.UUID(user_id_str)

    engine = create_async_engine(settings.database_url, pool_pre_ping=True)
    factory = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)

    async with factory() as db:
        service = MatchService(db)
        try:
            result = await service.run_scoring(user_id)
            await db.commit()
            return {
                "scored": result.scored,
                "skipped": result.skipped,
                "top_score": result.top_score,
                "resume_id": str(result.resume_id),
            }
        except Exception as exc:
            await db.rollback()
            raise
    await engine.dispose()  # unreachable but satisfies linters
