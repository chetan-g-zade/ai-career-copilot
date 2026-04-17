"""Resume application-layer request/response DTOs."""

from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict

from app.domain.resume.enums import ParseStatus, ResumeFileType
from app.domain.resume.schemas import ResumeParsedData


class ResumeResponse(BaseModel):
    """Safe serialisation of a Resume ORM row."""
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    user_id: uuid.UUID
    original_filename: str
    file_type: ResumeFileType
    file_size_bytes: int
    parse_status: ParseStatus
    parse_error: str | None
    is_active: bool
    version: int
    created_at: datetime
    updated_at: datetime


class ResumeDetailResponse(ResumeResponse):
    """ResumeResponse + full parsed data."""
    parsed_data: ResumeParsedData | None = None

    @classmethod
    def from_orm_with_parsed(cls, resume: object) -> "ResumeDetailResponse":
        """Build from ORM model, parsing the JSONB dict into ResumeParsedData."""
        from app.domain.resume.models import Resume as ResumeModel
        r: ResumeModel = resume  # type: ignore[assignment]
        parsed = (
            ResumeParsedData.model_validate(r.parsed_data)
            if r.parsed_data else None
        )
        return cls(
            id=r.id,
            user_id=r.user_id,
            original_filename=r.original_filename,
            file_type=r.file_type,
            file_size_bytes=r.file_size_bytes,
            parse_status=r.parse_status,
            parse_error=r.parse_error,
            is_active=r.is_active,
            version=r.version,
            created_at=r.created_at,
            updated_at=r.updated_at,
            parsed_data=parsed,
        )


class ResumeListResponse(BaseModel):
    items: list[ResumeResponse]
    total: int
