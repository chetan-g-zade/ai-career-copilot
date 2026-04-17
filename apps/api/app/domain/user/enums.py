"""
User domain enumerations.
"""

from __future__ import annotations

import enum


class UserRole(str, enum.Enum):
    """User permission levels."""
    USER = "user"
    ADMIN = "admin"


class AuditAction(str, enum.Enum):
    """Audit log event types."""
    REGISTER = "register"
    LOGIN = "login"
    LOGIN_FAILED = "login_failed"
    LOGOUT = "logout"
    TOKEN_REFRESH = "token_refresh"
    PASSWORD_CHANGE = "password_change"
    ACCOUNT_DELETED = "account_deleted"
    RESUME_UPLOADED = "resume_uploaded"
    JOB_MATCH_RUN = "job_match_run"
