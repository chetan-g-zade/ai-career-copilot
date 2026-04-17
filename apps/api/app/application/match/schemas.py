"""Match application-layer DTOs."""

from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict

from app.domain.match.schemas import MatchScore, SkillGapResult


class MatchResponse(BaseModel):
    """Ranked match with embedded score details and job summary."""
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    job_id: uuid.UUID
    resume_id: uuid.UUID | None

    # Denormalised for fast rendering
    overall_score: int
    grade: str
    recommendation: str

    # Full score breakdown
    score: MatchScore

    # Job snapshot (avoid extra JOIN on list endpoint)
    job_title: str
    job_company: str
    job_location: str
    job_is_remote: bool
    job_apply_url: str
    job_experience_level: str
    job_employment_type: str
    job_salary_min: int | None
    job_salary_max: int | None

    scored_at: datetime


class MatchListResponse(BaseModel):
    items: list[MatchResponse]
    total: int
    resume_id: uuid.UUID | None   # which resume was used for scoring


class RunMatchResponse(BaseModel):
    scored: int
    skipped: int                  # jobs with parse errors
    top_score: int | None
    resume_id: uuid.UUID
    duration_ms: float


class SkillGapResponse(BaseModel):
    match_id: uuid.UUID
    job_id: uuid.UUID
    job_title: str
    job_company: str
    overall_score: int
    analysis: SkillGapResult
    cached: bool = False
