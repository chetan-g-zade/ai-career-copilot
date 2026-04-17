"""JobRepository — database access layer for the job domain."""

from __future__ import annotations

import uuid

from sqlalchemy import func, or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.domain.job.enums import EmploymentType, ExperienceLevel, JobSource, JobStatus
from app.domain.job.models import Job
from app.domain.job.schemas import NormalisedJob
from app.infrastructure.logging import get_logger

logger = get_logger(__name__)


class JobRepository:
    def __init__(self, db: AsyncSession) -> None:
        self._db = db

    # ── Single-record queries ─────────────────────────────────────────────────

    async def get_by_id(self, job_id: uuid.UUID) -> Job | None:
        result = await self._db.execute(
            select(Job).where(Job.id == job_id)
        )
        return result.scalar_one_or_none()

    async def get_by_source_and_external_id(
        self, source: JobSource, external_id: str
    ) -> Job | None:
        result = await self._db.execute(
            select(Job).where(
                Job.source == source,
                Job.external_id == external_id,
            )
        )
        return result.scalar_one_or_none()

    # ── List queries with filtering + pagination ──────────────────────────────

    async def list_active(
        self,
        *,
        search: str | None = None,
        location: str | None = None,
        employment_type: EmploymentType | None = None,
        experience_level: ExperienceLevel | None = None,
        is_remote: bool | None = None,
        min_salary: int | None = None,
        skills: list[str] | None = None,
        offset: int = 0,
        limit: int = 20,
    ) -> tuple[list[Job], int]:
        """
        Return (jobs, total_count) with optional filters.

        Uses ILIKE for search across title + company + description.
        """
        stmt = select(Job).where(Job.status == JobStatus.ACTIVE)

        if search:
            pattern = f"%{search}%"
            stmt = stmt.where(
                or_(
                    Job.title.ilike(pattern),
                    Job.company.ilike(pattern),
                    Job.description.ilike(pattern),
                )
            )

        if location:
            stmt = stmt.where(Job.location.ilike(f"%{location}%"))

        if employment_type:
            stmt = stmt.where(Job.employment_type == employment_type)

        if experience_level:
            stmt = stmt.where(Job.experience_level == experience_level)

        if is_remote is not None:
            stmt = stmt.where(Job.is_remote == is_remote)

        if min_salary:
            # Filter where salary JSONB max_amount >= min_salary
            stmt = stmt.where(
                Job.salary["max_amount"].as_integer() >= min_salary
            )

        if skills:
            # Each skill must appear in skills_required array
            for skill in skills:
                stmt = stmt.where(
                    Job.skills_required.contains([skill])
                )

        # Count before pagination
        count_stmt = select(func.count()).select_from(stmt.subquery())
        total_result = await self._db.execute(count_stmt)
        total = total_result.scalar_one()

        # Apply ordering + pagination
        stmt = (
            stmt.order_by(Job.posted_at.desc().nulls_last(), Job.created_at.desc())
            .offset(offset)
            .limit(limit)
        )

        result = await self._db.execute(stmt)
        return list(result.scalars().all()), total

    async def get_all_active(self) -> list[Job]:
        """Fetch all active jobs (used by match engine)."""
        result = await self._db.execute(
            select(Job).where(Job.status == JobStatus.ACTIVE)
        )
        return list(result.scalars().all())

    # ── Upsert ────────────────────────────────────────────────────────────────

    async def upsert(self, normalised: NormalisedJob) -> tuple[Job, bool]:
        """
        Insert or update a job by (source, external_id).

        Returns (job, created) where created=True means a new row was inserted.
        """
        existing = await self.get_by_source_and_external_id(
            normalised.source, normalised.external_id
        )

        salary_dict = normalised.salary.model_dump() if normalised.salary else None

        if existing:
            # Update mutable fields
            await self._db.execute(
                update(Job)
                .where(Job.id == existing.id)
                .values(
                    title=normalised.title,
                    company=normalised.company,
                    location=normalised.location,
                    is_remote=normalised.is_remote,
                    description=normalised.description,
                    requirements=normalised.requirements,
                    employment_type=normalised.employment_type,
                    experience_level=normalised.experience_level,
                    skills_required=normalised.skills_required,
                    skills_preferred=normalised.skills_preferred,
                    salary=salary_dict,
                    apply_url=normalised.apply_url,
                    raw_data=normalised.raw_data,
                )
            )
            await self._db.refresh(existing)
            return existing, False
        else:
            job = Job(
                source=normalised.source,
                external_id=normalised.external_id,
                title=normalised.title,
                company=normalised.company,
                location=normalised.location,
                is_remote=normalised.is_remote,
                description=normalised.description,
                requirements=normalised.requirements,
                employment_type=normalised.employment_type,
                experience_level=normalised.experience_level,
                skills_required=normalised.skills_required,
                skills_preferred=normalised.skills_preferred,
                salary=salary_dict,
                apply_url=normalised.apply_url,
                posted_at=normalised.posted_at,
                raw_data=normalised.raw_data,
            )
            self._db.add(job)
            await self._db.flush()
            await self._db.refresh(job)
            return job, True
