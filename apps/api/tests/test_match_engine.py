"""
Tests for match domain schemas and engine utilities.
No AI calls made — tests the structural/logic layer only.
"""

from __future__ import annotations

import json
import pytest

from app.domain.match.schemas import (
    CriticalGap, LearningPhase, LearningResource,
    MatchScore, ScoreBreakdown, SkillGapResult,
)
from app.infrastructure.ai.match_engine import (
    _build_candidate_summary,
    _clean_json_response,
)
from app.domain.resume.schemas import (
    ExperienceEntry, PersonalInfo, ProjectEntry,
    ResumeParsedData, SkillSet,
)


# ── MatchScore tests ──────────────────────────────────────────────────────────

def _make_score(**kwargs) -> MatchScore:
    defaults = dict(
        overall_score=75,
        grade="B",
        recommendation="good_match",
        score_breakdown=ScoreBreakdown(
            skills_match=75, experience_match=70,
            education_match=65, seniority_match=80, location_match=100,
        ),
    )
    return MatchScore(**{**defaults, **kwargs})


class TestMatchScore:
    def test_valid_score(self) -> None:
        score = _make_score()
        assert score.overall_score == 75
        assert score.grade == "B"

    def test_score_bounds(self) -> None:
        with pytest.raises(Exception):
            _make_score(overall_score=101)
        with pytest.raises(Exception):
            _make_score(overall_score=-1)

    def test_serialise_roundtrip(self) -> None:
        score = _make_score(
            matching_skills=["Python", "FastAPI"],
            missing_skills=["Kubernetes"],
        )
        data = score.model_dump()
        restored = MatchScore.model_validate(data)
        assert restored.overall_score == score.overall_score
        assert restored.matching_skills == ["Python", "FastAPI"]

    def test_defaults_are_empty_lists(self) -> None:
        score = _make_score()
        assert score.matching_skills == []
        assert score.missing_skills == []
        assert score.gaps == []


# ── SkillGapResult tests ──────────────────────────────────────────────────────

class TestSkillGapResult:
    def test_valid_gap_result(self) -> None:
        gap = SkillGapResult(
            gap_severity="moderate",
            readiness_estimate="3-6 months",
            quick_wins=["Update LinkedIn", "Add Docker project"],
        )
        assert gap.gap_severity == "moderate"
        assert len(gap.quick_wins) == 2

    def test_with_learning_path(self) -> None:
        gap = SkillGapResult(
            gap_severity="critical",
            readiness_estimate="6-12 months",
            learning_path=[
                LearningPhase(
                    phase=1,
                    title="Learn Docker",
                    duration_weeks=2,
                    focus_areas=["Docker", "Containers"],
                    milestone="Deploy a containerised app",
                ),
                LearningPhase(
                    phase=2,
                    title="Learn Kubernetes",
                    duration_weeks=4,
                    focus_areas=["Kubernetes", "Helm"],
                    milestone="Deploy app to k8s cluster",
                ),
            ],
        )
        assert len(gap.learning_path) == 2
        assert gap.learning_path[0].phase == 1
        assert gap.learning_path[1].phase == 2

    def test_serialise_roundtrip(self) -> None:
        gap = SkillGapResult(
            gap_severity="minor",
            readiness_estimate="1 month",
        )
        data = gap.model_dump()
        restored = SkillGapResult.model_validate(data)
        assert restored.gap_severity == gap.gap_severity


# ── JSON cleaning tests ───────────────────────────────────────────────────────

class TestCleanJsonResponse:
    def test_plain_json_unchanged(self) -> None:
        raw = '{"overall_score": 75}'
        assert json.loads(_clean_json_response(raw))["overall_score"] == 75

    def test_strips_leading_trailing_whitespace(self) -> None:
        raw = '  \n{"overall_score": 75}\n  '
        assert json.loads(_clean_json_response(raw))["overall_score"] == 75

    def test_strips_code_fence(self) -> None:
        raw = "```json\n{\"overall_score\": 75}\n```"
        result = _clean_json_response(raw)
        assert json.loads(result)["overall_score"] == 75

    def test_strips_plain_code_fence(self) -> None:
        raw = "```\n{\"overall_score\": 75}\n```"
        result = _clean_json_response(raw)
        assert json.loads(result)["overall_score"] == 75


# ── Candidate summary builder tests ──────────────────────────────────────────

class TestBuildCandidateSummary:
    def _profile(self, **kwargs) -> ResumeParsedData:
        defaults = dict(
            personal_info=PersonalInfo(full_name="Jane Doe"),
            skills=SkillSet(technical=["Python", "FastAPI"]),
        )
        return ResumeParsedData(**{**defaults, **kwargs})

    def test_includes_name(self) -> None:
        summary = _build_candidate_summary(self._profile())
        assert "Jane Doe" in summary

    def test_includes_skills(self) -> None:
        summary = _build_candidate_summary(self._profile())
        assert "Python" in summary

    def test_includes_experience(self) -> None:
        profile = self._profile(
            experience=[
                ExperienceEntry(company="Stripe", title="Senior Engineer", is_current=True)
            ]
        )
        summary = _build_candidate_summary(profile)
        assert "Stripe" in summary

    def test_includes_seniority(self) -> None:
        profile = self._profile(seniority_level="senior", total_years_experience=6.0)
        summary = _build_candidate_summary(profile)
        assert "senior" in summary.lower()

    def test_caps_skills_at_20(self) -> None:
        # Use clearly distinct skill names that won't substring-match each other
        many_skills = [f"UniqueSkillToken{i:03d}" for i in range(30)]
        profile = self._profile(skills=SkillSet(technical=many_skills))
        summary = _build_candidate_summary(profile)
        # Count how many of the 30 distinct skill tokens appear in the summary
        skill_count = sum(1 for s in many_skills if s in summary)
        assert skill_count <= 20

    def test_empty_profile_does_not_crash(self) -> None:
        profile = ResumeParsedData(personal_info=PersonalInfo(full_name="Anonymous"))
        summary = _build_candidate_summary(profile)
        assert "Anonymous" in summary
