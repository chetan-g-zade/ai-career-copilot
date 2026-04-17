"""
Auth router.

Endpoints:
    POST /api/v1/auth/register  — create account
    POST /api/v1/auth/login     — get token pair
    POST /api/v1/auth/refresh   — rotate refresh token
    POST /api/v1/auth/logout    — invalidate tokens
    GET  /api/v1/auth/me        — current user profile
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.application.auth.schemas import (
    AuthResponse,
    LoginRequest,
    LogoutRequest,
    MessageResponse,
    RefreshRequest,
    TokenResponse,
    UserResponse,
)
from app.application.auth.service import AuthService
from app.infrastructure.database import get_db
from app.presentation.dependencies import (
    CurrentUser,
    get_current_user_with_token,
)

router = APIRouter(prefix="/api/v1/auth", tags=["Authentication"])


def _get_client_meta(request: Request) -> tuple[str | None, str | None]:
    """Extract IP and User-Agent from request for audit logging."""
    forwarded = request.headers.get("X-Forwarded-For")
    ip = forwarded.split(",")[0].strip() if forwarded else (
        request.client.host if request.client else None
    )
    ua = request.headers.get("User-Agent")
    return ip, ua


@router.post(
    "/register",
    response_model=AuthResponse,
    status_code=201,
    summary="Register a new account",
)
async def register(
    body: RegisterRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
) -> AuthResponse:
    ip, ua = _get_client_meta(request)
    service = AuthService(db)
    return await service.register(
        email=body.email,
        password=body.password,
        full_name=body.full_name,
        ip_address=ip,
        user_agent=ua,
    )


@router.post(
    "/login",
    response_model=AuthResponse,
    summary="Login with email and password",
)
async def login(
    body: LoginRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
) -> AuthResponse:
    ip, ua = _get_client_meta(request)
    service = AuthService(db)
    return await service.login(
        email=body.email,
        password=body.password,
        ip_address=ip,
        user_agent=ua,
    )


@router.post(
    "/refresh",
    response_model=TokenResponse,
    summary="Refresh access token",
)
async def refresh(
    body: RefreshRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
) -> TokenResponse:
    ip, _ = _get_client_meta(request)
    service = AuthService(db)
    return await service.refresh(
        refresh_token=body.refresh_token,
        ip_address=ip,
    )


@router.post(
    "/logout",
    response_model=MessageResponse,
    summary="Logout and invalidate tokens",
)
async def logout(
    body: LogoutRequest,
    request: Request,
    auth_data: tuple = Depends(get_current_user_with_token),
    db: AsyncSession = Depends(get_db),
) -> MessageResponse:
    user, token, exp_dt = auth_data
    ip, _ = _get_client_meta(request)
    service = AuthService(db)
    return await service.logout(
        access_token=token,
        access_token_exp=exp_dt,
        user_id=str(user.id),
        refresh_token=body.refresh_token,
        ip_address=ip,
    )


@router.get(
    "/me",
    response_model=UserResponse,
    summary="Get current user profile",
)
async def me(current_user: CurrentUser) -> UserResponse:
    return current_user
