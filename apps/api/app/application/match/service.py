"""
MatchService — match engine orchestration use cases.

run_scoring():
    1. Load user's active resume + parsed data
    2. Load all active jobs
    3. Score each job against the resume via MatchEngine
    4. Upsert results ordered by score (top MAX_MATCHES kept)
    5. Return RunMatchResponse with counts + top score

list_matches():
    Return ranked MatchResponse list with embedded job snapshot data.

get_skill_gap():
    1. Load match + job + resume
    2. Check Redis cache (TTL 3600s)
    3. If miss: call MatchEngine.analyze_skill_gap(), cache result
    4. Return SkillGapResponse
"""

from __future__ import annotations

import json
import time
import uuid
from datetime import UTC, datetime

from sqlalchemy.ext.asyncio import AsyncSession

from app.application.match.repository import MatchRepository
from app.application.match.schemas import (
    MatchListResponse,
    MatchResponse,
    RunMatchResponse,
    SkillGapResponse,
)
from app.application.resume.repository import ResumeRepository
from app.domain.match.schemas import MatchScore, SkillGapResult
from app.domain.resume.enums import ParseStatus
from app.domain.resume.schemas import ResumeParsedData
from app.infrastructure.ai.match_engine import MatchEngine
from app.infrastructure.jobs.factory import JobProviderFactory
from app.infrastructure.logging import get_logger
from app.infrastructure.redis_client import get_redis_client
from app.presentation.exceptions import NotFoundError, ValidationError as AppValidationError
from app.application.job.repository import JobRepository

logger = get_logger(__name__)

MAX_MATCHES = 50           # top N results kept per user
_SKILL_GAP_TTL = 3600      # Redis cache TTL for skill gap (1 hour)
_SKILL_GAP_PREFIX = "skill_gap:"


class MatchService:
    def __init__(self, db: AsyncSession) -> None:
        self._db = db
        self._match_repo = MatchRepository(db)
        self._resume_repo = ResumeRepository(db)
        self._job_repo = JobRepository(db)
        self._engine = MatchEngine()

    # ── Run scoring pipeline ──────────────────────────────────────────────────

    async def run_scoring(self, user_id: uuid.UUID) -> RunMatchResponse:
        """
        Score all active jobs against the user's active resume.
        Upserts results, keeps top MAX_MATCHES.
        """
        t0 = time.monotonic()

        # Load active resume
        resume = await self._resume_repo.get_active_for_user(user_id)
        if not resume:
            raise NotFoundError(
                "No active resume found. Please upload a resume before running matches."
            )
        if resume.parse_status != ParseStatus.COMPLETED or not resume.parsed_data:
            raise AppValidationError(
                "Your resume has not been successfully parsed yet. "
                "Please wait for parsing to complete or re-upload."
            )

        candidate_profile = ResumeParsedData.model_validate(resume.parsed_data)

        # Load all active jobs
        jobs = await self._job_repo.get_all_active()
        if not jobs:
            raise NotFoundError(
                "No jobs available to match against. "
                "Run POST /api/v1/jobs/sync first to populate the job database."
            )

        logger.info(
            "match_scoring_started",
            user_id=str(user_id),
            resume_id=str(resume.id),
            job_count=len(jobs),
        )

        scored = 0
        skipped = 0
        scores: list[tuple[MatchScore, uuid.UUID]] = []  # (score, job_id)

        for job in jobs:
            try:
                match_score = await self._engine.score_match(candidate_profile, job)
                scores.append((match_score, job.id))
                scored += 1
            except Exception as exc:
                logger.warning(
                    "match_score_failed",
                    job_id=str(job.id),
                    job_title=job.title,
                    error=str(exc),
                )
                skipped += 1

        # Sort by score descending, keep top MAX_MATCHES
        scores.sort(key=lambda x: x[0].overall_score, reverse=True)
        top_scores = scores[:MAX_MATCHES]

        # Upsert into DB
        for match_score, job_id in top_scores:
            await self._match_repo.upsert(
                user_id=user_id,
                job_id=job_id,
                resume_id=resume.id,
                score=match_score,
            )

        top_score = top_scores[0][0].overall_score if top_scores else None
        duration_ms = round((time.monotonic() - t0) * 1000, 2)

        logger.info(
            "match_scoring_completed",
            user_id=str(user_id),
            scored=scored,
            skipped=skipped,
            top_score=top_score,
            duration_ms=duration_ms,
        )

        return RunMatchResponse(
            scored=scored,
            skipped=skipped,
            top_score=top_score,
            resume_id=resume.id,
            duration_ms=duration_ms,
        )

    # ── List matches ──────────────────────────────────────────────────────────

    async def list_matches(
        self,
        user_id: uuid.UUID,
        *,
        min_score: int = 0,
        page: int = 1,
        page_size: int = 20,
    ) -> MatchListResponse:
        """Return ranked matches with embedded job snapshot data."""
        offset = (page - 1) * page_size
        matches, total = await self._match_repo.list_for_user(
            user_id,
            min_score=min_score,
            limit=page_size,
            offset=offset,
        )

        # Get the resume_id from the first match (all should use same resume)
        resume_id = matches[0].resume_id if matches else None

        # Build responses with job data joined in Python
        # (avoids complex async joinedload, acceptable for N ≤ 50)
        items: list[MatchResponse] = []
        for m in matches:
            job = await self._job_repo.get_by_id(m.job_id)
            if not job:
                continue  # job deleted after scoring — skip

            score = MatchScore.model_validate(m.score_data)
            salary = job.salary or {}

            items.append(MatchResponse(
                id=m.id,
                job_id=m.job_id,
                resume_id=m.resume_id,
                overall_score=m.overall_score,
                grade=m.grade,
                recommendation=m.recommendation,
                score=score,
                job_title=job.title,
                job_company=job.company,
                job_location=job.location,
                job_is_remote=job.is_remote,
                job_apply_url=job.apply_url,
                job_experience_level=job.experience_level.value,
                job_employment_type=job.employment_type.value,
                job_salary_min=salary.get("min_amount"),
                job_salary_max=salary.get("max_amount"),
                scored_at=m.scored_at,
            ))

        return MatchListResponse(
            items=items,
            total=total,
            resume_id=resume_id,
        )

    # ── Skill gap analysis ────────────────────────────────────────────────────

    async def get_skill_gap(
        self,
        match_id: uuid.UUID,
        user_id: uuid.UUID,
    ) -> SkillGapResponse:
        """
        Return skill gap analysis for a specific match.
        Checks Redis cache first; calls AI on miss.
        """
        match = await self._match_repo.get_by_id(match_id)
        if not match or match.user_id != user_id:
            raise NotFoundError(f"Match {match_id} not found.")

        job = await self._job_repo.get_by_id(match.job_id)
        if not job:
            raise NotFoundError("Associated job no longer exists.")

        # Check Redis cache
        cache_key = f"{_SKILL_GAP_PREFIX}{match_id}"
        redis = get_redis_client()
        cached_raw = await redis.get(cache_key)

        if cached_raw:
            logger.debug("skill_gap_cache_hit", match_id=str(match_id))
            analysis = SkillGapResult.model_validate(json.loads(cached_raw))
            return self._build_gap_response(match, job, analysis, cached=True)

        # Cache miss — call AI
        resume = await self._resume_repo.get_by_id(match.resume_id) if match.resume_id else None
        if not resume or not resume.parsed_data:
            raise AppValidationError("Associated resume data not found.")

        candidate_profile = ResumeParsedData.model_validate(resume.parsed_data)
        match_score = MatchScore.model_validate(match.score_data)

        logger.info(
            "skill_gap_ai_request",
            match_id=str(match_id),
            job_title=job.title,
        )

        analysis = await self._engine.analyze_skill_gap(
            candidate_profile=candidate_profile,
            job=job,
            match_score=match_score,
        )

        # Cache the result
        await redis.set(
            cache_key,
            json.dumps(analysis.model_dump()),
            ex=_SKILL_GAP_TTL,
        )

        return self._build_gap_response(match, job, analysis, cached=False)

    @staticmethod
    def _build_gap_response(
        match: object,
        job: object,
        analysis: SkillGapResult,
        *,
        cached: bool,
    ) -> SkillGapResponse:
        from app.domain.match.models import JobMatch
        from app.domain.job.models import Job

        m: JobMatch = match  # type: ignore[assignment]
        j: Job = job  # type: ignore[assignment]

        return SkillGapResponse(
            match_id=m.id,
            job_id=j.id,
            job_title=j.title,
            job_company=j.company,
            overall_score=m.overall_score,
            analysis=analysis,
            cached=cached,
        )
