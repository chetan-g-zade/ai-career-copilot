"""
AuthService — authentication use cases.

Each method is a self-contained use case:
    register   — create account, return tokens
    login      — verify credentials, return tokens
    refresh    — rotate refresh token, issue new access token
    logout     — revoke tokens, write audit log

The service layer:
  - Knows about domain models (User, AuditLog)
  - Knows about infrastructure (security, repository)
  - Does NOT know about HTTP (no Request/Response objects)
  - Returns DTOs, never ORM models
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

from sqlalchemy.ext.asyncio import AsyncSession

from app.application.auth.repository import UserRepository
from app.application.auth.schemas import AuthResponse, MessageResponse, TokenResponse, UserResponse
from app.domain.user.enums import AuditAction
from app.infrastructure.config import settings
from app.infrastructure.logging import get_logger
from app.infrastructure.security import (
    create_access_token,
    create_refresh_token,
    denylist_access_token,
    hash_password,
    revoke_refresh_token,
    validate_refresh_token,
    verify_password,
)
from app.presentation.exceptions import (
    AuthenticationError,
    ConflictError,
    NotFoundError,
)

logger = get_logger(__name__)


class AuthService:
    def __init__(self, db: AsyncSession) -> None:
        self._db = db
        self._repo = UserRepository(db)

    # ── Register ──────────────────────────────────────────────────────────────

    async def register(
        self,
        email: str,
        password: str,
        full_name: str | None = None,
        ip_address: str | None = None,
        user_agent: str | None = None,
    ) -> AuthResponse:
        """
        Create a new user account and return token pair.

        Raises:
            ConflictError — if email is already registered
        """
        if await self._repo.email_exists(email):
            raise ConflictError(
                f"An account with email '{email}' already exists.",
                error_code="EMAIL_ALREADY_REGISTERED",
            )

        hashed = hash_password(password)
        user = await self._repo.create(
            email=email,
            hashed_password=hashed,
            full_name=full_name,
        )

        tokens = await self._issue_token_pair(str(user.id), role=user.role.value)

        await self._repo.create_audit_log(
            action=AuditAction.REGISTER,
            user_id=user.id,
            ip_address=ip_address,
            user_agent=user_agent,
        )

        logger.info("user_registered", user_id=str(user.id), email=user.email)
        return AuthResponse(tokens=tokens, user=UserResponse.model_validate(user))

    # ── Login ─────────────────────────────────────────────────────────────────

    async def login(
        self,
        email: str,
        password: str,
        ip_address: str | None = None,
        user_agent: str | None = None,
    ) -> AuthResponse:
        """
        Verify credentials and return token pair.

        Raises:
            AuthenticationError — bad credentials or inactive account
        """
        user = await self._repo.get_by_email(email)

        # Use constant-time comparison to prevent timing attacks
        # Always call verify_password even if user not found
        password_valid = verify_password(
            password,
            user.hashed_password if user else "$2b$12$invalidhashXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXX",
        )

        if not user or not password_valid:
            # Log failed attempt (user_id may be None if user not found)
            await self._repo.create_audit_log(
                action=AuditAction.LOGIN_FAILED,
                user_id=user.id if user else None,
                ip_address=ip_address,
                user_agent=user_agent,
                metadata={"email": email},
            )
            raise AuthenticationError("Invalid email or password.")

        if not user.is_active:
            raise AuthenticationError("This account has been deactivated.")

        await self._repo.update_last_login(user.id)

        tokens = await self._issue_token_pair(str(user.id), role=user.role.value)

        await self._repo.create_audit_log(
            action=AuditAction.LOGIN,
            user_id=user.id,
            ip_address=ip_address,
            user_agent=user_agent,
        )

        logger.info("user_logged_in", user_id=str(user.id))
        return AuthResponse(tokens=tokens, user=UserResponse.model_validate(user))

    # ── Refresh ───────────────────────────────────────────────────────────────

    async def refresh(
        self,
        refresh_token: str,
        ip_address: str | None = None,
    ) -> TokenResponse:
        """
        Rotate refresh token and issue new access token.

        Raises:
            AuthenticationError — invalid or expired refresh token
        """
        user_id_str = await validate_refresh_token(refresh_token)
        if not user_id_str:
            raise AuthenticationError("Refresh token is invalid or expired.")

        import uuid
        user = await self._repo.get_by_id(uuid.UUID(user_id_str))
        if not user or not user.is_active:
            raise AuthenticationError("User account not found or deactivated.")

        # Rotate: revoke old, issue new
        await revoke_refresh_token(refresh_token)
        tokens = await self._issue_token_pair(str(user.id), role=user.role.value)

        await self._repo.create_audit_log(
            action=AuditAction.TOKEN_REFRESH,
            user_id=user.id,
            ip_address=ip_address,
        )

        logger.info("token_refreshed", user_id=str(user.id))
        return tokens

    # ── Logout ────────────────────────────────────────────────────────────────

    async def logout(
        self,
        access_token: str,
        access_token_exp: datetime,
        user_id: str,
        refresh_token: str | None = None,
        ip_address: str | None = None,
    ) -> MessageResponse:
        """
        Invalidate tokens and record logout.

        - Adds access token to Redis denylist (TTL = remaining lifetime)
        - Revokes refresh token if provided
        """
        await denylist_access_token(access_token, access_token_exp)

        if refresh_token:
            await revoke_refresh_token(refresh_token)

        import uuid
        await self._repo.create_audit_log(
            action=AuditAction.LOGOUT,
            user_id=uuid.UUID(user_id),
            ip_address=ip_address,
        )

        logger.info("user_logged_out", user_id=user_id)
        return MessageResponse(message="Successfully logged out.")

    # ── Get current user ──────────────────────────────────────────────────────

    async def get_user_by_id(self, user_id: str) -> UserResponse:
        """
        Fetch user by ID and return safe DTO.

        Raises:
            NotFoundError — if user doesn't exist
        """
        import uuid
        user = await self._repo.get_by_id(uuid.UUID(user_id))
        if not user:
            raise NotFoundError("User not found.")
        return UserResponse.model_validate(user)

    # ── Internal helpers ──────────────────────────────────────────────────────

    async def _issue_token_pair(self, user_id: str, role: str) -> TokenResponse:
        """Create and return an access + refresh token pair."""
        access_token = create_access_token(
            subject=user_id,
            extra_claims={"role": role},
        )
        refresh_token = await create_refresh_token(user_id)
        return TokenResponse(
            access_token=access_token,
            refresh_token=refresh_token,
            expires_in=settings.access_token_expire_minutes * 60,
        )
