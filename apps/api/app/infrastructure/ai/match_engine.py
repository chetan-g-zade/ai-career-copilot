"""
AI Match Engine.

Stateless class that wraps both matching prompts and calls the AI provider.

score_match():
    Builds a compact payload from candidate profile + job data,
    sends to AI using job_matcher.txt prompt, validates the structured
    response against MatchScore schema.

analyze_skill_gap():
    Sends candidate profile + target job + existing match score to AI
    using skill_gap.txt prompt, validates against SkillGapResult schema.

Token budgeting:
    Candidate summary: ~600 tokens max
    Job summary: ~400 tokens max
    Total input: ~1200 tokens — well within limits for all models
"""

from __future__ import annotations

import json
from pathlib import Path

from pydantic import ValidationError

from app.domain.job.models import Job
from app.domain.match.schemas import MatchScore, SkillGapResult
from app.domain.resume.schemas import ResumeParsedData
from app.infrastructure.ai.factory import AIProviderFactory
from app.infrastructure.config import settings
from app.infrastructure.logging import get_logger
from app.presentation.exceptions import ExternalServiceError

logger = get_logger(__name__)

# ── Prompt loading ────────────────────────────────────────────────────────────
# parents[5] = monorepo root (ai-career-copilot/)
_PROMPTS_DIR = Path(__file__).parents[5] / "prompts"


def _load_prompt(filename: str) -> str:
    path = _PROMPTS_DIR / filename
    try:
        return path.read_text(encoding="utf-8")
    except FileNotFoundError:
        logger.warning("prompt_file_not_found", path=str(path))
        return f"You are a career advisor. Analyze the following and return JSON. File: {filename}"


_MATCHER_PROMPT = _load_prompt("job_matcher.txt")
_SKILL_GAP_PROMPT = _load_prompt("skill_gap.txt")


def _clean_json_response(raw: str) -> str:
    """Strip markdown fences that AI models sometimes emit."""
    text = raw.strip()
    if text.startswith("```"):
        lines = text.split("\n")
        # Drop first line (```json or ```) and last line (```)
        inner = lines[1:] if len(lines) > 1 else lines
        if inner and inner[-1].strip() == "```":
            inner = inner[:-1]
        text = "\n".join(inner)
    return text.strip()


def _build_candidate_summary(profile: ResumeParsedData) -> str:
    """
    Build a compact, token-efficient candidate summary for the AI prompt.
    Avoids sending the full raw resume text — uses structured data instead.
    """
    parts: list[str] = []

    pi = profile.personal_info
    parts.append(f"Name: {pi.full_name}")
    if profile.seniority_level:
        parts.append(f"Seniority: {profile.seniority_level}")
    if profile.total_years_experience:
        parts.append(f"Years of experience: {profile.total_years_experience}")
    if profile.summary:
        parts.append(f"Summary: {profile.summary[:300]}")

    # Skills (top 20 to stay within token budget)
    all_skills = profile.all_skills()[:20]
    if all_skills:
        parts.append(f"Skills: {', '.join(all_skills)}")

    # Recent experience (last 3 roles)
    if profile.experience:
        parts.append("Recent experience:")
        for exp in profile.experience[:3]:
            current = " (current)" if exp.is_current else ""
            techs = f" | Tech: {', '.join(exp.technologies[:6])}" if exp.technologies else ""
            parts.append(f"  - {exp.title} at {exp.company}{current}{techs}")

    # Education
    if profile.education:
        edu = profile.education[0]
        parts.append(f"Education: {edu.degree} in {edu.field_of_study or 'N/A'} from {edu.institution}")

    return "\n".join(parts)


def _build_job_summary(job: Job) -> str:
    """Build a compact job summary for the AI prompt."""
    parts: list[str] = [
        f"Title: {job.title}",
        f"Company: {job.company}",
        f"Location: {job.location}",
        f"Employment type: {job.employment_type}",
        f"Experience level: {job.experience_level}",
        f"Required skills: {', '.join((job.skills_required or [])[:15])}",
    ]
    if job.skills_preferred:
        parts.append(f"Preferred skills: {', '.join((job.skills_preferred or [])[:10])}")
    if job.salary:
        s = job.salary
        parts.append(
            f"Salary: ${s.get('min_amount', 'N/A'):,} – ${s.get('max_amount', 'N/A'):,} {s.get('currency', 'USD')}/year"
        )
    # Truncated description
    if job.description:
        parts.append(f"Description: {job.description[:400]}")
    if job.requirements:
        parts.append(f"Requirements: {job.requirements[:300]}")
    return "\n".join(parts)


class MatchEngine:
    """
    Stateless AI-powered match scoring engine.

    All methods are async and use the configured AI provider.
    Instantiate per-request or as a singleton — no mutable state.
    """

    async def score_match(
        self,
        candidate_profile: ResumeParsedData,
        job: Job,
    ) -> MatchScore:
        """
        Score how well a candidate matches a job posting.

        Returns a validated MatchScore object.
        Raises ExternalServiceError if AI call or validation fails.
        """
        candidate_summary = _build_candidate_summary(candidate_profile)
        job_summary = _build_job_summary(job)

        user_message = (
            f"CANDIDATE PROFILE:\n{candidate_summary}\n\n"
            f"JOB POSTING:\n{job_summary}"
        )

        provider = AIProviderFactory.get()
        logger.debug(
            "match_score_request",
            provider=provider.provider_name,
            job_title=job.title,
            company=job.company,
        )

        raw = await provider.complete(
            system_prompt=_MATCHER_PROMPT,
            user_message=user_message,
            model=settings.ai_model_fast,  # Use fast model for bulk scoring
            temperature=0.1,
            max_tokens=1024,
        )

        cleaned = _clean_json_response(raw)

        try:
            data = json.loads(cleaned)
        except json.JSONDecodeError as exc:
            logger.error("match_score_invalid_json", raw=cleaned[:200], job_id=str(job.id))
            raise ExternalServiceError("AI returned invalid JSON for match scoring.") from exc

        try:
            return MatchScore.model_validate(data)
        except ValidationError as exc:
            logger.error("match_score_schema_mismatch", errors=exc.errors(), job_id=str(job.id))
            raise ExternalServiceError("AI match score response did not match expected schema.") from exc

    async def analyze_skill_gap(
        self,
        candidate_profile: ResumeParsedData,
        job: Job,
        match_score: MatchScore,
    ) -> SkillGapResult:
        """
        Generate a detailed skill gap analysis and learning roadmap.

        Uses the smart (more capable) model since this is on-demand.
        Returns a validated SkillGapResult object.
        """
        candidate_summary = _build_candidate_summary(candidate_profile)
        job_summary = _build_job_summary(job)

        # Include the match analysis so the AI has context on what's missing
        match_context = (
            f"Overall score: {match_score.overall_score}/100 ({match_score.grade})\n"
            f"Missing skills: {', '.join(match_score.missing_skills[:10])}\n"
            f"Gaps: {'; '.join(match_score.gaps[:5])}"
        )

        user_message = (
            f"CANDIDATE PROFILE:\n{candidate_summary}\n\n"
            f"TARGET ROLE:\n{job_summary}\n\n"
            f"MATCH ANALYSIS:\n{match_context}"
        )

        provider = AIProviderFactory.get()
        logger.debug(
            "skill_gap_request",
            provider=provider.provider_name,
            job_title=job.title,
        )

        raw = await provider.complete(
            system_prompt=_SKILL_GAP_PROMPT,
            user_message=user_message,
            model=settings.ai_model_smart,  # Use smart model for nuanced gap analysis
            temperature=0.2,
            max_tokens=2048,
        )

        cleaned = _clean_json_response(raw)

        try:
            data = json.loads(cleaned)
        except json.JSONDecodeError as exc:
            logger.error("skill_gap_invalid_json", raw=cleaned[:200])
            raise ExternalServiceError("AI returned invalid JSON for skill gap analysis.") from exc

        try:
            return SkillGapResult.model_validate(data)
        except ValidationError as exc:
            logger.error("skill_gap_schema_mismatch", errors=exc.errors())
            raise ExternalServiceError("AI skill gap response did not match expected schema.") from exc
