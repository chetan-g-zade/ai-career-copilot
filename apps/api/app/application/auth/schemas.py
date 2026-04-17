"""
Auth application-layer DTOs.

These are the data shapes crossing the presentation ↔ application boundary.
Never expose ORM models directly to the API layer.
"""

from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator


# ── Request schemas ───────────────────────────────────────────────────────────

class RegisterRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    full_name: str | None = Field(default=None, max_length=255)

    @field_validator("password")
    @classmethod
    def password_strength(cls, v: str) -> str:
        if not any(c.isdigit() for c in v):
            raise ValueError("Password must contain at least one digit")
        if not any(c.isalpha() for c in v):
            raise ValueError("Password must contain at least one letter")
        return v


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class RefreshRequest(BaseModel):
    refresh_token: str


class LogoutRequest(BaseModel):
    refresh_token: str | None = None   # optional; if provided, revokes refresh token too


# ── Response schemas ──────────────────────────────────────────────────────────

class TokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_in: int           # access token TTL in seconds


class UserResponse(BaseModel):
    """Safe user representation — never includes hashed_password."""
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    email: str
    full_name: str | None
    role: str
    is_active: bool
    is_verified: bool
    digest_enabled: bool
    created_at: datetime
    last_login_at: datetime | None


class AuthResponse(BaseModel):
    """Combined token + user info returned on login/register."""
    tokens: TokenResponse
    user: UserResponse


class MessageResponse(BaseModel):
    """Generic success message."""
    message: str
