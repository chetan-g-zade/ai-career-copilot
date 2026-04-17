"""
Shared FastAPI dependencies.

Provides:
    DbSession        — AsyncSession from pool
    RedisClient      — shared Redis client
    PaginationParams — page / page_size query params
    SearchParams     — q / sort_by / sort_dir query params
    get_current_user — JWT bearer auth → UserResponse
    CurrentUser      — Annotated type alias for route signatures
    RequireAdmin     — CurrentUser that also checks role == admin
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Annotated

from fastapi import Depends, Query, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jose import JWTError
from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import AsyncSession

from app.application.auth.schemas import UserResponse
from app.infrastructure.database import get_db as _get_db
from app.infrastructure.logging import get_logger
from app.infrastructure.redis_client import get_redis as _get_redis
from app.infrastructure.security import decode_access_token, is_token_denylisted
from app.presentation.exceptions import AuthenticationError, AuthorizationError

logger = get_logger(__name__)

DbSession = Annotated[AsyncSession, Depends(_get_db)]
RedisClient = Annotated[Redis, Depends(_get_redis)]

_bearer_scheme = HTTPBearer(auto_error=False)


async def get_current_user(
    request: Request,
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer_scheme),
    db: AsyncSession = Depends(_get_db),
) -> UserResponse:
    if not credentials:
        raise AuthenticationError("Authorization header missing or malformed.")
    token = credentials.credentials
    try:
        payload = decode_access_token(token)
    except JWTError as exc:
        raise AuthenticationError(f"Invalid or expired token: {exc}") from exc
    if await is_token_denylisted(token):
        raise AuthenticationError("Token has been revoked. Please log in again.")
    user_id: str | None = payload.get("sub")
    if not user_id:
        raise AuthenticationError("Token is missing subject claim.")
    from app.application.auth.repository import UserRepository
    import uuid
    repo = UserRepository(db)
    user = await repo.get_by_id(uuid.UUID(user_id))
    if not user:
        raise AuthenticationError("User account not found.")
    if not user.is_active:
        raise AuthenticationError("User account is deactivated.")
    return UserResponse.model_validate(user)


async def get_current_user_with_token(
    request: Request,
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer_scheme),
    db: AsyncSession = Depends(_get_db),
) -> tuple[UserResponse, str, datetime]:
    if not credentials:
        raise AuthenticationError("Authorization header missing or malformed.")
    token = credentials.credentials
    try:
        payload = decode_access_token(token)
    except JWTError as exc:
        raise AuthenticationError(f"Invalid or expired token: {exc}") from exc
    if await is_token_denylisted(token):
        raise AuthenticationError("Token has been revoked.")
    user_id: str | None = payload.get("sub")
    exp_ts: int | None = payload.get("exp")
    if not user_id or exp_ts is None:
        raise AuthenticationError("Token is missing required claims.")
    from app.application.auth.repository import UserRepository
    import uuid
    repo = UserRepository(db)
    user = await repo.get_by_id(uuid.UUID(user_id))
    if not user or not user.is_active:
        raise AuthenticationError("User account not found or deactivated.")
    exp_dt = datetime.fromtimestamp(exp_ts, tz=UTC)
    return UserResponse.model_validate(user), token, exp_dt


CurrentUser = Annotated[UserResponse, Depends(get_current_user)]


async def _require_admin(user: CurrentUser) -> UserResponse:
    if user.role != "admin":
        raise AuthorizationError("Admin access required.")
    return user


RequireAdmin = Annotated[UserResponse, Depends(_require_admin)]


@dataclass
class PaginationParams:
    page: int = Query(default=1, ge=1)
    page_size: int = Query(default=20, ge=1, le=100)

    def __post_init__(self) -> None:
        # Unwrap FastAPI Query objects when instantiated outside of a request
        # (e.g. in unit tests). Inside a request FastAPI resolves these normally.
        if hasattr(self.page, "default"):
            self.page = getattr(self.page, "default", 1)  # type: ignore[union-attr]
        if hasattr(self.page_size, "default"):
            self.page_size = getattr(self.page_size, "default", 20)  # type: ignore[union-attr]

    @property
    def offset(self) -> int:
        return (self.page - 1) * self.page_size

    @property
    def limit(self) -> int:
        return self.page_size


@dataclass
class SearchParams:
    q: str | None = Query(default=None)
    sort_by: str | None = Query(default=None)
    sort_dir: str = Query(default="desc", pattern="^(asc|desc)$")

    def __post_init__(self) -> None:
        for field in ("q", "sort_by", "sort_dir"):
            val = getattr(self, field)
            if hasattr(val, "default"):
                setattr(self, field, val.default)  # type: ignore[union-attr]
