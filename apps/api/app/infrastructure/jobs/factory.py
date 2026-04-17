"""
Job Provider Factory.

Returns the correct provider based on settings.
Mirrors the AI provider factory pattern.
"""

from __future__ import annotations

from functools import lru_cache

from app.infrastructure.jobs.base import BaseJobProvider
from app.infrastructure.jobs.mock_provider import MockJobProvider
from app.infrastructure.logging import get_logger

logger = get_logger(__name__)

_REGISTRY: dict[str, type[BaseJobProvider]] = {
    "mock": MockJobProvider,
    # "linkedin": LinkedInProvider,   # Phase 5+ extension point
    # "indeed": IndeedProvider,
}


@lru_cache(maxsize=1)
def _build_provider(provider_key: str) -> BaseJobProvider:
    provider_class = _REGISTRY.get(provider_key)
    if not provider_class:
        raise ValueError(
            f"Unknown job provider '{provider_key}'. Available: {list(_REGISTRY)}"
        )
    instance = provider_class()
    logger.info("job_provider_initialized", provider=provider_key)
    return instance


class JobProviderFactory:
    @staticmethod
    def get(provider: str = "mock") -> BaseJobProvider:
        """Return the named job provider singleton."""
        return _build_provider(provider)

    @staticmethod
    def reset() -> None:
        """Clear cached providers (for tests)."""
        _build_provider.cache_clear()

    @staticmethod
    def available() -> list[str]:
        return list(_REGISTRY.keys())
