"""
JobMatch ORM model.

One row per (user, job) pair — re-running scoring upserts the same row.
score_data stores the full MatchScore as JSONB.
"""

from __future__ import annotations

import uuid
from datetime import UTC, datetime

from sqlalchemy import DateTime, ForeignKey, Index, Integer, String, UniqueConstraint
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.infrastructure.database import Base


class JobMatch(Base):
    __tablename__ = "job_matches"
    __table_args__ = (
        UniqueConstraint("user_id", "job_id", name="uq_job_matches_user_job"),
        Index("ix_job_matches_user_id", "user_id"),
        Index("ix_job_matches_overall_score", "overall_score"),
        Index("ix_job_matches_scored_at", "scored_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
    )
    job_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("jobs.id", ondelete="CASCADE"),
        nullable=False,
    )
    resume_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("resumes.id", ondelete="SET NULL"),
        nullable=True,
    )

    # Denormalised score fields for fast ORDER BY / WHERE without JSONB parsing
    overall_score: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    grade: Mapped[str] = mapped_column(String(4), nullable=False, default="F")
    recommendation: Mapped[str] = mapped_column(String(32), nullable=False, default="no_match")

    # Full structured score (MatchScore serialised as JSONB)
    score_data: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)

    scored_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(UTC),
        nullable=False,
    )

    def __repr__(self) -> str:
        return (
            f"<JobMatch user={self.user_id} job={self.job_id} "
            f"score={self.overall_score} grade={self.grade}>"
        )
