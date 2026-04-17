"""
Celery tasks: daily digest email workflow.

Two tasks:
    dispatch_daily_digests_task  — coordinator: finds all digest-enabled
                                   users and fans out individual tasks
    send_digest_to_user_task     — per-user: fetches top 5 matches,
                                   renders HTML email, sends via SMTP

Fan-out pattern ensures:
  - Each user email is independently retried on failure
  - Coordinator does not time out on large user bases
  - Each task's failure is isolated
"""

from __future__ import annotations

import asyncio
import uuid

from app.infrastructure.celery.celery_app import celery_app
from app.infrastructure.logging import get_logger

logger = get_logger(__name__)


@celery_app.task(
    name="app.infrastructure.celery.tasks.digest.dispatch_daily_digests_task",
    bind=True,
)
def dispatch_daily_digests_task(self) -> dict:  # noqa: ANN001
    """
    Coordinator task — runs at 08:00 UTC daily.

    Queries all users with digest_enabled=True and submits one
    send_digest_to_user_task per user.
    """
    logger.info("dispatch_daily_digests_started")

    user_ids = asyncio.run(_get_digest_user_ids())
    dispatched = 0

    for user_id_str in user_ids:
        send_digest_to_user_task.delay(user_id_str)
        dispatched += 1

    logger.info("dispatch_daily_digests_completed", dispatched=dispatched)
    return {"dispatched": dispatched}


@celery_app.task(
    name="app.infrastructure.celery.tasks.digest.send_digest_to_user_task",
    bind=True,
    max_retries=3,
    default_retry_delay=300,
    autoretry_for=(Exception,),
    retry_backoff=True,
)
def send_digest_to_user_task(self, user_id_str: str) -> dict:  # noqa: ANN001
    """
    Per-user digest task.

    1. Load user email
    2. Load top 5 job matches (score >= 60)
    3. Render HTML digest email
    4. Send via SMTP
    """
    logger.info("send_digest_started", user_id=user_id_str)

    try:
        result = asyncio.run(_send_digest(user_id_str))
        logger.info(
            "send_digest_completed",
            user_id=user_id_str,
            sent=result["sent"],
            match_count=result["match_count"],
        )
        return result
    except Exception as exc:
        logger.error(
            "send_digest_failed",
            user_id=user_id_str,
            error=str(exc),
            exc_info=True,
        )
        raise


async def _get_digest_user_ids() -> list[str]:
    """Return list of user ID strings for all digest-enabled, active users."""
    from sqlalchemy import select
    from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
    from app.infrastructure.config import settings
    from app.domain.user.models import User

    engine = create_async_engine(settings.database_url, pool_pre_ping=True)
    factory = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)

    async with factory() as db:
        result = await db.execute(
            select(User.id).where(
                User.is_active == True,      # noqa: E712
                User.digest_enabled == True, # noqa: E712
            )
        )
        ids = [str(row[0]) for row in result.fetchall()]

    await engine.dispose()
    return ids


async def _send_digest(user_id_str: str) -> dict:
    """Full per-user digest pipeline."""
    from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
    from app.infrastructure.config import settings
    from app.domain.user.models import User
    from app.application.match.repository import MatchRepository
    from app.domain.match.schemas import MatchScore
    from app.domain.job.models import Job
    from app.infrastructure.email import EmailService
    from sqlalchemy import select

    user_id = uuid.UUID(user_id_str)

    engine = create_async_engine(settings.database_url, pool_pre_ping=True)
    factory = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)

    async with factory() as db:
        # Load user
        user_result = await db.execute(select(User).where(User.id == user_id))
        user = user_result.scalar_one_or_none()
        if not user:
            logger.warning("digest_user_not_found", user_id=user_id_str)
            await engine.dispose()
            return {"sent": False, "reason": "user_not_found", "match_count": 0}

        if not user.digest_enabled:
            await engine.dispose()
            return {"sent": False, "reason": "digest_disabled", "match_count": 0}

        # Load top 5 matches (score >= 60)
        match_repo = MatchRepository(db)
        matches, total = await match_repo.list_for_user(
            user_id, min_score=60, limit=5, offset=0
        )

        if not matches:
            logger.info("digest_no_matches", user_id=user_id_str)
            await engine.dispose()
            return {"sent": False, "reason": "no_matches", "match_count": 0}

        # Build job cards for email template
        job_cards = []
        for match in matches:
            job_result = await db.execute(select(Job).where(Job.id == match.job_id))
            job = job_result.scalar_one_or_none()
            if not job:
                continue
            score_data = MatchScore.model_validate(match.score_data)
            salary = job.salary or {}
            job_cards.append({
                "title": job.title,
                "company": job.company,
                "location": job.location,
                "is_remote": job.is_remote,
                "employment_type": job.employment_type.value.replace("_", " ").title(),
                "experience_level": job.experience_level.value.title(),
                "overall_score": match.overall_score,
                "grade": match.grade,
                "recommendation": match.recommendation.replace("_", " ").title(),
                "matching_skills": score_data.matching_skills[:5],
                "missing_skills": score_data.missing_skills[:3],
                "ai_summary": score_data.ai_summary,
                "apply_url": job.apply_url,
                "salary_min": salary.get("min_amount"),
                "salary_max": salary.get("max_amount"),
            })

    await engine.dispose()

    if not job_cards:
        return {"sent": False, "reason": "jobs_unavailable", "match_count": 0}

    # Send email
    email_service = EmailService()
    sent = await email_service.send_digest(
        to_email=user.email,
        to_name=user.full_name or user.email,
        job_cards=job_cards,
    )

    return {"sent": sent, "match_count": len(job_cards), "email": user.email}
