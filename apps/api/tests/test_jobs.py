"""
Tests for job provider and service logic (no DB required).
"""

from __future__ import annotations

import asyncio

import pytest

from app.domain.job.enums import EmploymentType, ExperienceLevel, JobSource
from app.domain.job.schemas import NormalisedJob, SalaryRange
from app.infrastructure.jobs.mock_provider import MockJobProvider
from app.infrastructure.jobs.factory import JobProviderFactory


class TestMockJobProvider:
    def setup_method(self) -> None:
        self.provider = MockJobProvider()

    def test_fetch_returns_60_jobs(self) -> None:
        jobs = asyncio.run(self.provider.fetch())
        assert len(jobs) == 60

    def test_deterministic_seed(self) -> None:
        p1 = MockJobProvider()
        p2 = MockJobProvider()
        j1 = asyncio.run(p1.fetch())
        j2 = asyncio.run(p2.fetch())
        assert [j.external_id for j in j1] == [j.external_id for j in j2]

    def test_all_jobs_have_required_fields(self) -> None:
        jobs = asyncio.run(self.provider.fetch())
        for job in jobs:
            assert job.title
            assert job.company
            assert job.location
            assert job.skills_required
            assert job.source == JobSource.MOCK
            assert job.external_id

    def test_all_jobs_have_salary(self) -> None:
        jobs = asyncio.run(self.provider.fetch())
        assert all(j.salary is not None for j in jobs)
        assert all(j.salary.min_amount >= 100_000 for j in jobs)  # type: ignore[union-attr]

    def test_keyword_filter_reduces_results(self) -> None:
        all_jobs = asyncio.run(self.provider.fetch())
        python_jobs = asyncio.run(self.provider.fetch(keywords=["Python"]))
        assert 0 < len(python_jobs) < len(all_jobs)
        for j in python_jobs:
            has_kw = "python" in j.title.lower() or any(
                "python" in s.lower() for s in j.skills_required
            )
            assert has_kw

    def test_limit_is_respected(self) -> None:
        jobs = asyncio.run(self.provider.fetch(limit=10))
        assert len(jobs) == 10

    def test_remote_jobs_exist(self) -> None:
        jobs = asyncio.run(self.provider.fetch())
        remote = [j for j in jobs if j.is_remote]
        assert len(remote) > 0

    def test_multiple_experience_levels_present(self) -> None:
        jobs = asyncio.run(self.provider.fetch())
        levels = {j.experience_level for j in jobs}
        assert ExperienceLevel.MID in levels
        assert ExperienceLevel.SENIOR in levels

    def test_source_name(self) -> None:
        assert self.provider.source_name == "mock"


class TestSalaryRange:
    def test_midpoint_both_values(self) -> None:
        s = SalaryRange(min_amount=100_000, max_amount=200_000)
        assert s.midpoint == 150_000

    def test_midpoint_min_only(self) -> None:
        s = SalaryRange(min_amount=120_000)
        assert s.midpoint == 120_000

    def test_midpoint_none_when_empty(self) -> None:
        s = SalaryRange()
        assert s.midpoint is None


class TestJobProviderFactory:
    def setup_method(self) -> None:
        JobProviderFactory.reset()

    def test_get_mock_provider(self) -> None:
        p = JobProviderFactory.get("mock")
        assert p.source_name == "mock"

    def test_unknown_provider_raises(self) -> None:
        with pytest.raises(ValueError, match="Unknown job provider"):
            JobProviderFactory.get("nonexistent")

    def test_singleton_same_instance(self) -> None:
        p1 = JobProviderFactory.get("mock")
        p2 = JobProviderFactory.get("mock")
        assert p1 is p2

    def test_available_includes_mock(self) -> None:
        assert "mock" in JobProviderFactory.available()
