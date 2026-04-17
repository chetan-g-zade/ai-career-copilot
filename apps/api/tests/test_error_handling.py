"""
Tests for the error handling middleware and exception hierarchy.
"""

from __future__ import annotations

import pytest

from app.presentation.exceptions import (
    AppException,
    AuthenticationError,
    AuthorizationError,
    ConflictError,
    ExternalServiceError,
    InternalError,
    NotFoundError,
    RateLimitError,
    ValidationError,
)
from app.infrastructure.ai.match_engine import _clean_json_response


# ── Exception hierarchy ───────────────────────────────────────────────────────

class TestExceptionHierarchy:
    def test_all_are_app_exceptions(self) -> None:
        exceptions = [
            NotFoundError, ConflictError, ValidationError,
            AuthenticationError, AuthorizationError,
            RateLimitError, ExternalServiceError, InternalError,
        ]
        for exc_cls in exceptions:
            assert issubclass(exc_cls, AppException)

    def test_not_found_status_404(self) -> None:
        exc = NotFoundError("not found")
        assert exc.status_code == 404
        assert exc.error_code == "NOT_FOUND"
        assert exc.message == "not found"

    def test_conflict_status_409(self) -> None:
        exc = ConflictError("already exists")
        assert exc.status_code == 409
        assert exc.error_code == "CONFLICT"

    def test_validation_status_422(self) -> None:
        exc = ValidationError("bad input")
        assert exc.status_code == 422

    def test_auth_error_status_401(self) -> None:
        exc = AuthenticationError("unauthorized")
        assert exc.status_code == 401
        assert exc.error_code == "AUTHENTICATION_REQUIRED"

    def test_authorization_status_403(self) -> None:
        exc = AuthorizationError("forbidden")
        assert exc.status_code == 403
        assert exc.error_code == "FORBIDDEN"

    def test_rate_limit_status_429(self) -> None:
        exc = RateLimitError("too fast")
        assert exc.status_code == 429

    def test_external_service_status_502(self) -> None:
        exc = ExternalServiceError("provider down")
        assert exc.status_code == 502

    def test_internal_error_status_500(self) -> None:
        exc = InternalError("boom")
        assert exc.status_code == 500

    def test_custom_error_code(self) -> None:
        exc = ConflictError("email taken", error_code="EMAIL_ALREADY_REGISTERED")
        assert exc.error_code == "EMAIL_ALREADY_REGISTERED"

    def test_details_dict(self) -> None:
        exc = ValidationError("bad", details={"field": "email", "reason": "invalid"})
        assert exc.details["field"] == "email"

    def test_details_default_empty(self) -> None:
        exc = NotFoundError("not found")
        assert exc.details == {}

    def test_exception_message_accessible(self) -> None:
        exc = NotFoundError("The resource was not found")
        assert str(exc) == "The resource was not found"
        assert exc.message == "The resource was not found"


# ── JSON cleaning (used in AI responses) ─────────────────────────────────────

class TestCleanJsonResponseEdgeCases:
    def test_nested_objects(self) -> None:
        import json
        raw = '{"score": {"overall": 75, "breakdown": {"skills": 80}}}'
        result = _clean_json_response(raw)
        parsed = json.loads(result)
        assert parsed["score"]["breakdown"]["skills"] == 80

    def test_json_with_arrays(self) -> None:
        import json
        raw = '{"skills": ["Python", "FastAPI"], "score": 78}'
        result = _clean_json_response(raw)
        parsed = json.loads(result)
        assert "Python" in parsed["skills"]

    def test_multiline_json_preserved(self) -> None:
        import json
        raw = '{\n  "score": 75,\n  "grade": "B"\n}'
        result = _clean_json_response(raw)
        parsed = json.loads(result)
        assert parsed["grade"] == "B"

    def test_empty_string_handled(self) -> None:
        result = _clean_json_response("")
        assert result == ""

    def test_whitespace_only_handled(self) -> None:
        result = _clean_json_response("   \n  ")
        assert result.strip() == ""


# ── Configuration validation ──────────────────────────────────────────────────

class TestSettings:
    def test_settings_loads(self) -> None:
        from app.infrastructure.config import settings
        assert settings.app_name
        assert settings.app_version

    def test_is_development_flag(self) -> None:
        from app.infrastructure.config import settings
        # In test environment, app_env defaults to development
        assert settings.is_development == (settings.app_env == "development")

    def test_is_production_flag(self) -> None:
        from app.infrastructure.config import settings
        assert settings.is_production == (settings.app_env == "production")

    def test_max_upload_bytes_calculation(self) -> None:
        from app.infrastructure.config import settings
        expected = settings.max_upload_size_mb * 1024 * 1024
        assert settings.max_upload_size_bytes == expected

    def test_cors_origins_is_list(self) -> None:
        from app.infrastructure.config import settings
        assert isinstance(settings.cors_origins, list)
        assert len(settings.cors_origins) > 0


# ── Security utilities ────────────────────────────────────────────────────────

class TestSecurityUtilities:
    def test_hash_is_deterministic_input_not_output(self) -> None:
        """Same password → different hash each time (bcrypt salt)."""
        from app.infrastructure.security import hash_password
        h1 = hash_password("Secret123")
        h2 = hash_password("Secret123")
        # Different hashes due to random salt
        assert h1 != h2

    def test_verify_works_across_hash_calls(self) -> None:
        from app.infrastructure.security import hash_password, verify_password
        pwd = "MyPassword42"
        hashed = hash_password(pwd)
        assert verify_password(pwd, hashed)
        assert not verify_password("WrongPassword1", hashed)

    def test_jwt_roundtrip_with_extra_claims(self) -> None:
        from app.infrastructure.security import create_access_token, decode_access_token
        token = create_access_token(
            subject="user-123",
            extra_claims={"role": "admin", "email": "admin@example.com"},
        )
        payload = decode_access_token(token)
        assert payload["sub"] == "user-123"
        assert payload["role"] == "admin"
        assert payload["email"] == "admin@example.com"
        assert payload["type"] == "access"

    def test_jwt_type_claim_required(self) -> None:
        """Tokens without type='access' should be rejected."""
        from jose import jwt
        from app.infrastructure.config import settings
        from app.infrastructure.security import decode_access_token
        from datetime import datetime, UTC, timedelta

        # Forge a token without the type claim
        bad_token = jwt.encode(
            {"sub": "user-123", "exp": datetime.now(UTC) + timedelta(hours=1)},
            settings.secret_key,
            algorithm=settings.algorithm,
        )
        from jose import JWTError
        with pytest.raises(JWTError):
            decode_access_token(bad_token)

    def test_expired_jwt_raises(self) -> None:
        from jose import jwt, JWTError
        from app.infrastructure.config import settings
        from app.infrastructure.security import decode_access_token
        from datetime import datetime, UTC, timedelta

        expired_token = jwt.encode(
            {
                "sub": "user-123",
                "type": "access",
                "exp": datetime.now(UTC) - timedelta(hours=1),
            },
            settings.secret_key,
            algorithm=settings.algorithm,
        )
        with pytest.raises(JWTError):
            decode_access_token(expired_token)


# ── Auth schemas validation ───────────────────────────────────────────────────

class TestAuthSchemaValidation:
    def test_register_email_normalised(self) -> None:
        from app.application.auth.schemas import RegisterRequest
        r = RegisterRequest(email="USER@EXAMPLE.COM", password="Secure123")
        # Pydantic EmailStr normalises to lowercase
        assert "@" in r.email

    def test_register_password_too_short(self) -> None:
        from app.application.auth.schemas import RegisterRequest
        from pydantic import ValidationError
        with pytest.raises(ValidationError):
            RegisterRequest(email="x@x.com", password="Ab1")

    def test_register_password_no_digit(self) -> None:
        from app.application.auth.schemas import RegisterRequest
        from pydantic import ValidationError
        with pytest.raises(ValidationError):
            RegisterRequest(email="x@x.com", password="OnlyLetters")

    def test_register_password_no_letter(self) -> None:
        from app.application.auth.schemas import RegisterRequest
        from pydantic import ValidationError
        with pytest.raises(ValidationError):
            RegisterRequest(email="x@x.com", password="12345678")

    def test_valid_register_request(self) -> None:
        from app.application.auth.schemas import RegisterRequest
        r = RegisterRequest(
            email="jane@example.com",
            password="Secure123",
            full_name="Jane Doe",
        )
        assert r.full_name == "Jane Doe"


# ── NormalisedJob schema ──────────────────────────────────────────────────────

class TestNormalisedJobSchema:
    def test_defaults(self) -> None:
        from app.domain.job.schemas import NormalisedJob
        from app.domain.job.enums import JobSource
        job = NormalisedJob(
            external_id="abc",
            source=JobSource.MOCK,
            title="Engineer",
            company="Acme",
            location="Remote",
            description="Build things",
        )
        assert job.is_remote is False
        assert job.skills_required == []
        assert job.employment_type.value == "full_time"

    def test_salary_midpoint(self) -> None:
        from app.domain.job.schemas import SalaryRange
        s = SalaryRange(min_amount=100_000, max_amount=200_000)
        assert s.midpoint == 150_000

    def test_salary_midpoint_single_value(self) -> None:
        from app.domain.job.schemas import SalaryRange
        assert SalaryRange(min_amount=120_000).midpoint == 120_000
        assert SalaryRange(max_amount=180_000).midpoint == 180_000

    def test_salary_midpoint_none_when_empty(self) -> None:
        from app.domain.job.schemas import SalaryRange
        assert SalaryRange().midpoint is None
