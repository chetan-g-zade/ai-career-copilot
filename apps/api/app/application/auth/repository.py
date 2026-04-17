"""
UserRepository.

All database queries related to users and audit logs live here.
Services never write raw SQL — they call repository methods.

Pattern: repository methods accept/return domain models (ORM objects).
The service layer converts them to DTOs before returning to the API.
"""

from __future__ import annotations

import json
import uuid
from datetime import UTC, datetime

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.domain.user.enums import AuditAction
from app.domain.user.models import AuditLog, User
from app.infrastructure.logging import get_logger

logger = get_logger(__name__)


class UserRepository:
    def __init__(self, db: AsyncSession) -> None:
        self._db = db

    # ── Queries ───────────────────────────────────────────────────────────────

    async def get_by_id(self, user_id: uuid.UUID) -> User | None:
        result = await self._db.execute(
            select(User).where(User.id == user_id)
        )
        return result.scalar_one_or_none()

    async def get_by_email(self, email: str) -> User | None:
        result = await self._db.execute(
            select(User).where(User.email == email.lower().strip())
        )
        return result.scalar_one_or_none()

    async def email_exists(self, email: str) -> bool:
        result = await self._db.execute(
            select(User.id).where(User.email == email.lower().strip())
        )
        return result.scalar_one_or_none() is not None

    # ── Mutations ─────────────────────────────────────────────────────────────

    async def create(
        self,
        email: str,
        hashed_password: str,
        full_name: str | None = None,
    ) -> User:
        user = User(
            email=email.lower().strip(),
            hashed_password=hashed_password,
            full_name=full_name,
        )
        self._db.add(user)
        await self._db.flush()   # assigns id without committing
        await self._db.refresh(user)
        logger.info("user_created", user_id=str(user.id), email=user.email)
        return user

    async def update_last_login(self, user_id: uuid.UUID) -> None:
        await self._db.execute(
            update(User)
            .where(User.id == user_id)
            .values(last_login_at=datetime.now(UTC))
        )

    async def set_active(self, user_id: uuid.UUID, *, active: bool) -> None:
        await self._db.execute(
            update(User)
            .where(User.id == user_id)
            .values(is_active=active)
        )

    # ── Audit log ─────────────────────────────────────────────────────────────

    async def create_audit_log(
        self,
        action: AuditAction,
        user_id: uuid.UUID | None = None,
        ip_address: str | None = None,
        user_agent: str | None = None,
        metadata: dict | None = None,
    ) -> AuditLog:
        log = AuditLog(
            user_id=user_id,
            action=action,
            ip_address=ip_address,
            user_agent=user_agent,
            metadata_=json.dumps(metadata) if metadata else None,
        )
        self._db.add(log)
        await self._db.flush()
        return log
