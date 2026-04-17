"""ResumeRepository — database access for the resume domain."""

from __future__ import annotations

import uuid

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.domain.resume.enums import ParseStatus, ResumeFileType
from app.domain.resume.models import Resume
from app.infrastructure.logging import get_logger

logger = get_logger(__name__)


class ResumeRepository:
    def __init__(self, db: AsyncSession) -> None:
        self._db = db

    async def create(
        self,
        user_id: uuid.UUID,
        original_filename: str,
        stored_filename: str,
        file_type: ResumeFileType,
        file_size_bytes: int,
        version: int = 1,
    ) -> Resume:
        resume = Resume(
            user_id=user_id,
            original_filename=original_filename,
            stored_filename=stored_filename,
            file_type=file_type,
            file_size_bytes=file_size_bytes,
            version=version,
            parse_status=ParseStatus.PENDING,
        )
        self._db.add(resume)
        await self._db.flush()
        await self._db.refresh(resume)
        return resume

    async def get_by_id(self, resume_id: uuid.UUID) -> Resume | None:
        result = await self._db.execute(
            select(Resume).where(Resume.id == resume_id)
        )
        return result.scalar_one_or_none()

    async def get_by_id_and_user(
        self,
        resume_id: uuid.UUID,
        user_id: uuid.UUID,
    ) -> Resume | None:
        result = await self._db.execute(
            select(Resume).where(
                Resume.id == resume_id,
                Resume.user_id == user_id,
            )
        )
        return result.scalar_one_or_none()

    async def list_by_user(self, user_id: uuid.UUID) -> list[Resume]:
        result = await self._db.execute(
            select(Resume)
            .where(Resume.user_id == user_id)
            .order_by(Resume.created_at.desc())
        )
        return list(result.scalars().all())

    async def get_active_for_user(self, user_id: uuid.UUID) -> Resume | None:
        result = await self._db.execute(
            select(Resume).where(
                Resume.user_id == user_id,
                Resume.is_active == True,  # noqa: E712
            )
        )
        return result.scalar_one_or_none()

    async def count_by_user(self, user_id: uuid.UUID) -> int:
        from sqlalchemy import func
        result = await self._db.execute(
            select(func.count()).where(Resume.user_id == user_id)
        )
        return result.scalar_one()

    async def deactivate_all_for_user(self, user_id: uuid.UUID) -> None:
        """Mark all user's resumes inactive before setting a new active one."""
        await self._db.execute(
            update(Resume)
            .where(Resume.user_id == user_id)
            .values(is_active=False)
        )

    async def update_parse_result(
        self,
        resume_id: uuid.UUID,
        *,
        status: ParseStatus,
        raw_text: str | None = None,
        parsed_data: dict | None = None,
        parse_error: str | None = None,
    ) -> None:
        values: dict = {"parse_status": status}
        if raw_text is not None:
            values["raw_text"] = raw_text
        if parsed_data is not None:
            values["parsed_data"] = parsed_data
        if parse_error is not None:
            values["parse_error"] = parse_error
        await self._db.execute(
            update(Resume).where(Resume.id == resume_id).values(**values)
        )
