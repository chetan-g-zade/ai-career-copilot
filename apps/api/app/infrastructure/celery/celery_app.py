"""
Celery application instance.

Configured with Redis as both broker and result backend.
Beat schedule defines all periodic tasks.

Worker startup:
    celery -A app.infrastructure.celery.celery_app worker --loglevel=info

Beat startup:
    celery -A app.infrastructure.celery.celery_app beat --loglevel=info

Inspect:
    celery -A app.infrastructure.celery.celery_app inspect active
"""

from __future__ import annotations

from celery import Celery
from celery.schedules import crontab

from app.infrastructure.config import settings
from app.infrastructure.logging import configure_logging, get_logger

# Configure structlog before Celery touches logging
configure_logging()
logger = get_logger(__name__)


def create_celery_app() -> Celery:
    app = Celery(
        "ai_career_copilot",
        broker=settings.celery_broker_url,
        backend=settings.celery_result_backend,
        include=[
            "app.infrastructure.celery.tasks.jobs",
            "app.infrastructure.celery.tasks.matching",
            "app.infrastructure.celery.tasks.digest",
        ],
    )

    app.conf.update(
        # Serialisation
        task_serializer="json",
        result_serializer="json",
        accept_content=["json"],
        # Timezone
        timezone="UTC",
        enable_utc=True,
        # Reliability
        task_acks_late=True,                    # ack after task completes, not before
        task_reject_on_worker_lost=True,        # re-queue if worker dies mid-task
        worker_prefetch_multiplier=1,           # one task at a time per worker slot
        # Result expiry
        result_expires=86400,                   # 24 hours
        # Retries
        task_default_retry_delay=60,            # 1 minute default retry delay
        task_max_retries=3,
        # Beat schedule
        beat_schedule={
            # Sync jobs from all providers every 6 hours
            "sync-jobs-every-6h": {
                "task": "app.infrastructure.celery.tasks.jobs.sync_jobs_task",
                "schedule": crontab(minute=0, hour="*/6"),
                "args": (["mock"],),
                "kwargs": {"limit": 100},
                "options": {"expires": 21600},  # don't run if missed by >6h
            },
            # Send daily digest at 08:00 UTC
            "daily-digest-0800-utc": {
                "task": "app.infrastructure.celery.tasks.digest.dispatch_daily_digests_task",
                "schedule": crontab(minute=0, hour=8),
                "options": {"expires": 3600},
            },
        },
    )

    logger.info(
        "celery_app_created",
        broker=settings.celery_broker_url,
        tasks=app.conf.include,
    )
    return app


celery_app: Celery = create_celery_app()
