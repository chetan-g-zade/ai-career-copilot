"""Job ORM model."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime

from sqlalchemy import (
    Boolean, DateTime, Enum, Index, Integer, String, Text, UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.domain.job.enums import EmploymentType, ExperienceLevel, JobSource, JobStatus
from app.infrastructure.database import Base


class Job(Base):
    __tablename__ = "jobs"
    __table_args__ = (
        UniqueConstraint("source", "external_id", name="uq_jobs_source_external_id"),
        Index("ix_jobs_source", "source"),
        Index("ix_jobs_status", "status"),
        Index("ix_jobs_experience_level", "experience_level"),
        Index("ix_jobs_employment_type", "employment_type"),
        Index("ix_jobs_is_remote", "is_remote"),
        Index("ix_jobs_posted_at", "posted_at"),
        # GIN index on JSONB array enables fast containment queries:
        #   WHERE skills_required @> '["Python"]'
        Index("ix_jobs_skills_required_gin", "skills_required", postgresql_using="gin"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )

    # ── Provider identity ──────────────────────────────────────────
    source: Mapped[JobSource] = mapped_column(
        Enum(JobSource, name="job_source"), nullable=False
    )
    external_id: Mapped[str] = mapped_column(String(512), nullable=False)

    # ── Core ──────────────────────────────────────────────────────
    title: Mapped[str] = mapped_column(String(512), nullable=False)
    company: Mapped[str] = mapped_column(String(255), nullable=False)
    location: Mapped[str] = mapped_column(String(255), nullable=False)
    is_remote: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False, default="")
    requirements: Mapped[str] = mapped_column(Text, nullable=False, default="")

    # ── Classification ────────────────────────────────────────────
    employment_type: Mapped[EmploymentType] = mapped_column(
        Enum(EmploymentType, name="employment_type"), nullable=False,
        default=EmploymentType.FULL_TIME,
    )
    experience_level: Mapped[ExperienceLevel] = mapped_column(
        Enum(ExperienceLevel, name="experience_level"), nullable=False,
        default=ExperienceLevel.MID,
    )
    skills_required: Mapped[list] = mapped_column(JSONB, nullable=False, default=list)
    skills_preferred: Mapped[list] = mapped_column(JSONB, nullable=False, default=list)

    # ── Compensation (JSONB) ──────────────────────────────────────
    salary: Mapped[dict | None] = mapped_column(JSONB, nullable=True)

    # ── Meta ──────────────────────────────────────────────────────
    apply_url: Mapped[str] = mapped_column(String(2048), nullable=False, default="")
    status: Mapped[JobStatus] = mapped_column(
        Enum(JobStatus, name="job_status"), nullable=False,
        default=JobStatus.ACTIVE,
    )
    posted_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    expires_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    raw_data: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)

    # ── Sync timestamps ───────────────────────────────────────────
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(UTC), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(UTC),
        onupdate=lambda: datetime.now(UTC),
        nullable=False,
    )

    def __repr__(self) -> str:
        return f"<Job id={self.id} title={self.title!r} company={self.company!r}>"
