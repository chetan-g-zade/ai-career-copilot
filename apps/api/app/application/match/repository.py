"""MatchRepository — database access layer for the match domain."""

from __future__ import annotations

import uuid

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.domain.match.models import JobMatch
from app.domain.match.schemas import MatchScore
from app.infrastructure.logging import get_logger

logger = get_logger(__name__)


class MatchRepository:
    def __init__(self, db: AsyncSession) -> None:
        self._db = db

    async def get_by_id(self, match_id: uuid.UUID) -> JobMatch | None:
        result = await self._db.execute(
            select(JobMatch).where(JobMatch.id == match_id)
        )
        return result.scalar_one_or_none()

    async def get_by_user_and_job(
        self, user_id: uuid.UUID, job_id: uuid.UUID
    ) -> JobMatch | None:
        result = await self._db.execute(
            select(JobMatch).where(
                JobMatch.user_id == user_id,
                JobMatch.job_id == job_id,
            )
        )
        return result.scalar_one_or_none()

    async def list_for_user(
        self,
        user_id: uuid.UUID,
        *,
        min_score: int = 0,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[list[JobMatch], int]:
        """Return (matches, total) ordered by overall_score DESC."""
        from sqlalchemy import func

        base = (
            select(JobMatch)
            .where(
                JobMatch.user_id == user_id,
                JobMatch.overall_score >= min_score,
            )
        )

        count_result = await self._db.execute(
            select(func.count()).select_from(base.subquery())
        )
        total = count_result.scalar_one()

        result = await self._db.execute(
            base.order_by(JobMatch.overall_score.desc())
            .offset(offset)
            .limit(limit)
        )
        return list(result.scalars().all()), total

    async def upsert(
        self,
        user_id: uuid.UUID,
        job_id: uuid.UUID,
        resume_id: uuid.UUID | None,
        score: MatchScore,
    ) -> tuple[JobMatch, bool]:
        """
        Insert or update a match record for (user_id, job_id).
        Returns (match, created).
        """
        from datetime import UTC, datetime

        existing = await self.get_by_user_and_job(user_id, job_id)

        score_dict = score.model_dump()

        if existing:
            await self._db.execute(
                update(JobMatch)
                .where(JobMatch.id == existing.id)
                .values(
                    resume_id=resume_id,
                    overall_score=score.overall_score,
                    grade=score.grade,
                    recommendation=score.recommendation,
                    score_data=score_dict,
                    scored_at=datetime.now(UTC),
                )
            )
            await self._db.refresh(existing)
            return existing, False
        else:
            match = JobMatch(
                user_id=user_id,
                job_id=job_id,
                resume_id=resume_id,
                overall_score=score.overall_score,
                grade=score.grade,
                recommendation=score.recommendation,
                score_data=score_dict,
            )
            self._db.add(match)
            await self._db.flush()
            await self._db.refresh(match)
            return match, True

    async def delete_for_user(self, user_id: uuid.UUID) -> int:
        """Delete all matches for a user (before re-scoring). Returns count deleted."""
        from sqlalchemy import delete, func, select

        count_result = await self._db.execute(
            select(func.count()).where(JobMatch.user_id == user_id)
        )
        count = count_result.scalar_one()

        await self._db.execute(
            delete(JobMatch).where(JobMatch.user_id == user_id)
        )
        return count
