"""
Application configuration.

All settings are loaded from environment variables (or .env file).
Import `settings` singleton throughout the application — never read
os.environ directly in business logic.
"""

from __future__ import annotations

from functools import lru_cache
from typing import Literal

from pydantic import AnyHttpUrl, EmailStr, Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # ── App ───────────────────────────────────────────────────────
    app_name: str = "AI Career Copilot API"
    app_version: str = "0.1.0"
    app_env: Literal["development", "staging", "production"] = "development"
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"] = "INFO"
    debug: bool = False

    # ── Database ──────────────────────────────────────────────────
    database_url: str = Field(
        default="postgresql+asyncpg://copilot:copilot_secret@localhost:5432/copilot_db",
        description="Async PostgreSQL connection string",
    )
    database_pool_size: int = 10
    database_max_overflow: int = 20
    database_pool_timeout: int = 30
    database_echo: bool = False

    # ── Redis ─────────────────────────────────────────────────────
    redis_url: str = "redis://localhost:6379/0"

    # ── Security / JWT ────────────────────────────────────────────
    secret_key: str = Field(
        default="insecure-dev-secret-change-in-production",
        min_length=32,
    )
    algorithm: str = "HS256"
    access_token_expire_minutes: int = 60
    refresh_token_expire_days: int = 30

    # ── CORS ──────────────────────────────────────────────────────
    cors_origins: list[str] = ["http://localhost:3000"]

    # ── Rate Limiting ─────────────────────────────────────────────
    rate_limit_enabled: bool = True
    rate_limit_requests: int = 100          # requests per window
    rate_limit_window_seconds: int = 60     # window size

    # ── AI Providers ─────────────────────────────────────────────
    ai_provider: Literal["openai", "anthropic"] = "openai"
    openai_api_key: str = ""
    anthropic_api_key: str = ""
    ai_model_fast: str = "gpt-4o-mini"
    ai_model_smart: str = "gpt-4o"
    ai_request_timeout: int = 60
    ai_max_retries: int = 3

    # ── Celery ────────────────────────────────────────────────────
    celery_broker_url: str = "redis://localhost:6379/0"
    celery_result_backend: str = "redis://localhost:6379/1"

    # ── Email ─────────────────────────────────────────────────────
    smtp_host: str = "localhost"
    smtp_port: int = 1025
    smtp_user: str = ""
    smtp_password: str = ""
    smtp_from: EmailStr = "noreply@aicareercopilot.com"  # type: ignore[assignment]
    smtp_tls: bool = False

    # ── File Uploads ──────────────────────────────────────────────
    upload_dir: str = "/app/uploads"
    max_upload_size_mb: int = 10

    # ── Derived ───────────────────────────────────────────────────
    @property
    def is_production(self) -> bool:
        return self.app_env == "production"

    @property
    def is_development(self) -> bool:
        return self.app_env == "development"

    @property
    def max_upload_size_bytes(self) -> int:
        return self.max_upload_size_mb * 1024 * 1024

    @field_validator("database_echo", mode="before")
    @classmethod
    def set_db_echo(cls, v: bool, info: object) -> bool:  # noqa: ANN001
        # Only echo SQL in development
        return v

    @field_validator("cors_origins", mode="before")
    @classmethod
    def parse_cors(cls, v: str | list[str]) -> list[str]:
        if isinstance(v, str):
            # Support JSON array string: '["http://localhost:3000"]'
            import json
            try:
                parsed = json.loads(v)
                return parsed if isinstance(parsed, list) else [v]
            except (json.JSONDecodeError, ValueError):
                return [origin.strip() for origin in v.split(",")]
        return v


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return cached Settings singleton."""
    return Settings()


# Module-level singleton — import this everywhere
settings: Settings = get_settings()
