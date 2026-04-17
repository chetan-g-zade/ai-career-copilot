"""
JobService — job synchronisation and query use cases.

sync_from_provider:
    Fetches jobs from a named provider, upserts each one,
    returns a SyncResponse with created/updated counts.

list_jobs:
    Paginated, filtered list of active jobs.

get_job:
    Single job by ID with 404 on miss.
"""

from __future__ import annotations

import time
import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from app.application.job.repository import JobRepository
from app.application.job.schemas import JobListResponse, JobResponse, SyncResponse
from app.domain.job.enums import EmploymentType, ExperienceLevel
from app.infrastructure.jobs.factory import JobProviderFactory
from app.infrastructure.logging import get_logger
from app.presentation.exceptions import NotFoundError

logger = get_logger(__name__)


class JobService:
    def __init__(self, db: AsyncSession) -> None:
        self._db = db
        self._repo = JobRepository(db)

    async def sync_from_provider(
        self,
        provider_name: str = "mock",
        *,
        keywords: list[str] | None = None,
        location: str | None = None,
        limit: int = 100,
    ) -> SyncResponse:
        """
        Fetch jobs from provider and upsert into DB.
        Returns counts of created vs updated records.
        """
        t0 = time.monotonic()
        provider = JobProviderFactory.get(provider_name)

        logger.info(
            "job_sync_started",
            provider=provider_name,
            keywords=keywords,
            location=location,
            limit=limit,
        )

        jobs = await provider.fetch(
            keywords=keywords,
            location=location,
            limit=limit,
        )

        created = updated = 0
        for normalised in jobs:
            _, was_created = await self._repo.upsert(normalised)
            if was_created:
                created += 1
            else:
                updated += 1

        duration_ms = round((time.monotonic() - t0) * 1000, 2)
        logger.info(
            "job_sync_completed",
            provider=provider_name,
            total=len(jobs),
            created=created,
            updated=updated,
            duration_ms=duration_ms,
        )

        return SyncResponse(
            created=created,
            updated=updated,
            total_fetched=len(jobs),
            provider=provider_name,
            duration_ms=duration_ms,
        )

    async def list_jobs(
        self,
        *,
        search: str | None = None,
        location: str | None = None,
        employment_type: str | None = None,
        experience_level: str | None = None,
        is_remote: bool | None = None,
        min_salary: int | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> JobListResponse:
        offset = (page - 1) * page_size

        emp_type = EmploymentType(employment_type) if employment_type else None
        exp_level = ExperienceLevel(experience_level) if experience_level else None

        jobs, total = await self._repo.list_active(
            search=search,
            location=location,
            employment_type=emp_type,
            experience_level=exp_level,
            is_remote=is_remote,
            min_salary=min_salary,
            offset=offset,
            limit=page_size,
        )

        pages = max(1, (total + page_size - 1) // page_size)

        return JobListResponse(
            items=[JobResponse.from_orm(j) for j in jobs],
            total=total,
            page=page,
            page_size=page_size,
            pages=pages,
        )

    async def get_job(self, job_id: uuid.UUID) -> JobResponse:
        job = await self._repo.get_by_id(job_id)
        if not job:
            raise NotFoundError(f"Job {job_id} not found.")
        return JobResponse.from_orm(job)
