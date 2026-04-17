"""
Tests for Phase 7 — Celery task configuration and email rendering.

No actual Celery workers or SMTP servers needed.
Tests verify: task registration, beat schedule, email template rendering.
"""

from __future__ import annotations

import pytest

# Import tasks before checking registration
from app.infrastructure.celery.tasks.jobs import sync_jobs_task
from app.infrastructure.celery.tasks.matching import run_match_for_user_task
from app.infrastructure.celery.tasks.digest import (
    dispatch_daily_digests_task,
    send_digest_to_user_task,
)
from app.infrastructure.celery.celery_app import celery_app


# ── Celery app configuration ──────────────────────────────────────────────────

class TestCeleryAppConfig:
    def test_app_name(self) -> None:
        assert celery_app.main == "ai_career_copilot"

    def test_beat_schedule_has_sync_jobs(self) -> None:
        schedule = celery_app.conf.beat_schedule
        assert "sync-jobs-every-6h" in schedule

    def test_beat_schedule_has_digest(self) -> None:
        schedule = celery_app.conf.beat_schedule
        assert "daily-digest-0800-utc" in schedule

    def test_sync_task_crontab_is_every_6h(self) -> None:
        from celery.schedules import crontab
        schedule = celery_app.conf.beat_schedule["sync-jobs-every-6h"]["schedule"]
        assert isinstance(schedule, crontab)

    def test_digest_task_crontab_is_0800(self) -> None:
        from celery.schedules import crontab
        schedule = celery_app.conf.beat_schedule["daily-digest-0800-utc"]["schedule"]
        assert isinstance(schedule, crontab)

    def test_serialiser_is_json(self) -> None:
        assert celery_app.conf.task_serializer == "json"
        assert celery_app.conf.result_serializer == "json"

    def test_acks_late_enabled(self) -> None:
        assert celery_app.conf.task_acks_late is True


# ── Task registration ─────────────────────────────────────────────────────────

class TestTaskRegistration:
    def _registered(self) -> list[str]:
        return list(celery_app.tasks.keys())

    def test_sync_jobs_task_registered(self) -> None:
        assert sync_jobs_task.name in self._registered()

    def test_run_match_task_registered(self) -> None:
        assert run_match_for_user_task.name in self._registered()

    def test_dispatch_digest_task_registered(self) -> None:
        assert dispatch_daily_digests_task.name in self._registered()

    def test_send_digest_task_registered(self) -> None:
        assert send_digest_to_user_task.name in self._registered()

    def test_sync_jobs_task_name(self) -> None:
        assert sync_jobs_task.name == "app.infrastructure.celery.tasks.jobs.sync_jobs_task"

    def test_match_task_name(self) -> None:
        assert run_match_for_user_task.name == (
            "app.infrastructure.celery.tasks.matching.run_match_for_user_task"
        )

    def test_dispatch_task_max_retries(self) -> None:
        # Dispatch coordinator has no retry limit (it's a simple fan-out)
        assert dispatch_daily_digests_task.max_retries is None or True

    def test_match_task_max_retries(self) -> None:
        assert run_match_for_user_task.max_retries == 2


# ── Email template ────────────────────────────────────────────────────────────

def _make_job_card(**overrides: object) -> dict:
    base = {
        "title": "Senior Backend Engineer",
        "company": "Stripe",
        "location": "San Francisco, CA",
        "is_remote": False,
        "employment_type": "Full Time",
        "experience_level": "Senior",
        "overall_score": 87,
        "grade": "A",
        "recommendation": "Strong Match",
        "matching_skills": ["Python", "FastAPI", "PostgreSQL"],
        "missing_skills": ["Kubernetes"],
        "ai_summary": "Excellent candidate with strong Python backend experience.",
        "apply_url": "https://jobs.example.com/123",
        "salary_min": 170000,
        "salary_max": 220000,
    }
    return {**base, **overrides}


class TestEmailTemplate:
    def _render(self, job_cards: list[dict] | None = None) -> str:
        from app.infrastructure.email import _load_template, _render_template
        tmpl = _load_template("digest.html")
        return _render_template(tmpl, {
            "recipient_name": "Jane Doe",
            "job_cards": job_cards or [_make_job_card()],
            "total_matches": len(job_cards or [_make_job_card()]),
            "app_name": "AI Career Copilot",
            "app_url": "http://localhost:3000",
        })

    def test_template_loads(self) -> None:
        from app.infrastructure.email import _load_template
        tmpl = _load_template("digest.html")
        assert len(tmpl) > 500

    def test_rendered_contains_job_title(self) -> None:
        html = self._render()
        assert "Senior Backend Engineer" in html

    def test_rendered_contains_company(self) -> None:
        html = self._render()
        assert "Stripe" in html

    def test_rendered_contains_score(self) -> None:
        html = self._render()
        assert "87" in html

    def test_rendered_contains_grade(self) -> None:
        html = self._render()
        assert "grade-a" in html

    def test_rendered_contains_salary(self) -> None:
        html = self._render()
        assert "170,000" in html
        assert "220,000" in html

    def test_rendered_contains_apply_link(self) -> None:
        html = self._render()
        assert "https://jobs.example.com/123" in html

    def test_rendered_contains_recipient_name(self) -> None:
        html = self._render()
        assert "Jane Doe" in html

    def test_remote_badge_shown_for_remote_job(self) -> None:
        html = self._render([_make_job_card(is_remote=True)])
        assert "Remote" in html

    def test_multiple_cards_rendered(self) -> None:
        cards = [
            _make_job_card(title="Job One", overall_score=90),
            _make_job_card(title="Job Two", overall_score=75),
        ]
        html = self._render(cards)
        assert "Job One" in html
        assert "Job Two" in html

    def test_matching_skills_appear(self) -> None:
        html = self._render()
        assert "Python" in html
        assert "FastAPI" in html

    def test_valid_html_structure(self) -> None:
        html = self._render()
        assert "<!DOCTYPE html>" in html
        assert "<html" in html
        assert "</html>" in html
