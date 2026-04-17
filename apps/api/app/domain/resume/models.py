"""
Resume ORM model.

One user → many resume versions.
`is_active` flags the resume used for job matching.
`parsed_data` stores the full ResumeParsedData as JSONB.
"""

from __future__ import annotations

import uuid
from datetime import UTC, datetime

from sqlalchemy import Boolean, DateTime, Enum, ForeignKey, Index, Integer, String, Text
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.domain.resume.enums import ParseStatus, ResumeFileType
from app.infrastructure.database import Base


class Resume(Base):
    __tablename__ = "resumes"
    __table_args__ = (
        Index("ix_resumes_user_id", "user_id"),
        Index("ix_resumes_created_at", "created_at"),
        Index("ix_resumes_parse_status", "parse_status"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
    )

    # ── File metadata ─────────────────────────────────────────────
    original_filename: Mapped[str] = mapped_column(String(512), nullable=False)
    stored_filename: Mapped[str] = mapped_column(String(512), nullable=False)
    file_type: Mapped[ResumeFileType] = mapped_column(
        Enum(ResumeFileType, name="resume_file_type"), nullable=False
    )
    file_size_bytes: Mapped[int] = mapped_column(Integer, nullable=False)

    # ── Raw extracted text (before AI parse) ─────────────────────
    raw_text: Mapped[str | None] = mapped_column(Text, nullable=True)

    # ── Parse pipeline state ──────────────────────────────────────
    parse_status: Mapped[ParseStatus] = mapped_column(
        Enum(ParseStatus, name="parse_status"),
        default=ParseStatus.PENDING,
        nullable=False,
    )
    parse_error: Mapped[str | None] = mapped_column(Text, nullable=True)

    # ── Parsed structured data (JSONB) ────────────────────────────
    parsed_data: Mapped[dict | None] = mapped_column(JSONB, nullable=True)

    # ── Version management ────────────────────────────────────────
    is_active: Mapped[bool] = mapped_column(
        Boolean, default=True, nullable=False,
        comment="The resume used for job matching",
    )
    version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)

    # ── Timestamps ────────────────────────────────────────────────
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(UTC),
        nullable=False,
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(UTC),
        onupdate=lambda: datetime.now(UTC),
        nullable=False,
    )

    def __repr__(self) -> str:
        return (
            f"<Resume id={self.id} user_id={self.user_id} "
            f"status={self.parse_status} active={self.is_active}>"
        )
