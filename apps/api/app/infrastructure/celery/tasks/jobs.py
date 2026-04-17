"""
Celery task: sync jobs from providers.

Runs every 6 hours via beat schedule.
Also callable manually: sync_jobs_task.delay(["mock"])
"""

from __future__ import annotations

import asyncio
import time

from app.infrastructure.celery.celery_app import celery_app
from app.infrastructure.logging import get_logger

logger = get_logger(__name__)


@celery_app.task(
    name="app.infrastructure.celery.tasks.jobs.sync_jobs_task",
    bind=True,
    max_retries=3,
    default_retry_delay=120,
    autoretry_for=(Exception,),
    retry_backoff=True,
    retry_backoff_max=600,
)
def sync_jobs_task(
    self,  # noqa: ANN001
    providers: list[str] | None = None,
    *,
    limit: int = 100,
) -> dict:
    """
    Fetch and upsert jobs from one or more providers.

    Args:
        providers:  List of provider names. Defaults to ["mock"].
        limit:      Max jobs to fetch per provider.

    Returns dict with per-provider sync results.
    """
    providers = providers or ["mock"]
    t0 = time.monotonic()
    results = {}

    logger.info("sync_jobs_task_started", providers=providers, limit=limit)

    for provider_name in providers:
        try:
            # JobService.sync_from_provider is async; run it in an event loop
            result = asyncio.run(_sync_provider(provider_name, limit=limit))
            results[provider_name] = result
            logger.info(
                "sync_jobs_provider_done",
                provider=provider_name,
                created=result["created"],
                updated=result["updated"],
            )
        except Exception as exc:
            logger.error(
                "sync_jobs_provider_failed",
                provider=provider_name,
                error=str(exc),
                exc_info=True,
            )
            results[provider_name] = {"error": str(exc)}

    duration_ms = round((time.monotonic() - t0) * 1000, 2)
    logger.info("sync_jobs_task_completed", results=results, duration_ms=duration_ms)
    return {"providers": results, "duration_ms": duration_ms}


async def _sync_provider(provider_name: str, *, limit: int) -> dict:
    """Async helper — runs the full sync pipeline in an event loop."""
    from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
    from app.infrastructure.config import settings
    from app.application.job.service import JobService

    engine = create_async_engine(settings.database_url, pool_pre_ping=True)
    factory = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)

    async with factory() as db:
        service = JobService(db)
        sync_result = await service.sync_from_provider(provider_name, limit=limit)
        await db.commit()

    await engine.dispose()
    return {
        "created": sync_result.created,
        "updated": sync_result.updated,
        "total_fetched": sync_result.total_fetched,
    }
