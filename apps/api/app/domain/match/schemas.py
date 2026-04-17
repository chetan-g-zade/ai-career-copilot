"""
Match domain value objects.

MatchScore mirrors prompts/job_matcher.txt output schema exactly.
SkillGapResult mirrors prompts/skill_gap.txt output schema exactly.

Both are validated against AI responses before being stored.
"""

from __future__ import annotations

from pydantic import BaseModel, Field


# ── MatchScore ────────────────────────────────────────────────────────────────

class ScoreBreakdown(BaseModel):
    skills_match: int = Field(ge=0, le=100)
    experience_match: int = Field(ge=0, le=100)
    education_match: int = Field(ge=0, le=100)
    seniority_match: int = Field(ge=0, le=100)
    location_match: int = Field(ge=0, le=100)


class MatchScore(BaseModel):
    """
    Structured output from the job_matcher.txt prompt.
    Stored as JSONB in job_matches.score_data.
    """
    overall_score: int = Field(ge=0, le=100)
    grade: str                           # A+, A, B+, etc.
    recommendation: str                  # strong_match | good_match | etc.
    score_breakdown: ScoreBreakdown
    matching_skills: list[str] = Field(default_factory=list)
    missing_skills: list[str] = Field(default_factory=list)
    bonus_skills: list[str] = Field(default_factory=list)
    strengths: list[str] = Field(default_factory=list)
    gaps: list[str] = Field(default_factory=list)
    ai_summary: str = ""
    application_advice: str = ""
    estimated_salary_fit: bool | None = None


# ── SkillGapResult ────────────────────────────────────────────────────────────

class LearningResource(BaseModel):
    type: str                            # course | book | project | certification | documentation
    title: str
    provider: str
    url: str | None = None
    estimated_hours: int | None = None
    is_free: bool = False


class CriticalGap(BaseModel):
    skill: str
    importance: str                      # required | highly_desired | nice_to_have
    current_level: str                   # none | beginner | intermediate | advanced
    target_level: str
    learning_resources: list[LearningResource] = Field(default_factory=list)


class LearningPhase(BaseModel):
    phase: int
    title: str
    duration_weeks: int
    focus_areas: list[str] = Field(default_factory=list)
    milestone: str = ""


class SkillGapResult(BaseModel):
    """
    Structured output from the skill_gap.txt prompt.
    Cached in Redis, not persisted to DB (expensive, on-demand).
    """
    gap_severity: str                    # critical | moderate | minor | none
    readiness_estimate: str
    critical_gaps: list[CriticalGap] = Field(default_factory=list)
    learning_path: list[LearningPhase] = Field(default_factory=list)
    quick_wins: list[str] = Field(default_factory=list)
    resume_improvements: list[str] = Field(default_factory=list)
    overall_advice: str = ""
