"""
AI Provider Factory.

Returns the correct provider instance based on `settings.ai_provider`.
The instance is cached (singleton) — one HTTP connection pool per provider.

Usage:
    provider = AIProviderFactory.get()
    text = await provider.complete(system_prompt, user_message)

Adding a new provider:
    1. Create `app/infrastructure/ai/my_provider.py` implementing BaseAIProvider
    2. Register it in `_REGISTRY` below
    3. Set AI_PROVIDER=my_provider in .env
"""

from __future__ import annotations

from functools import lru_cache

from app.infrastructure.ai.anthropic_provider import AnthropicProvider
from app.infrastructure.ai.base import BaseAIProvider
from app.infrastructure.ai.openai_provider import OpenAIProvider
from app.infrastructure.config import settings
from app.infrastructure.logging import get_logger

logger = get_logger(__name__)

_REGISTRY: dict[str, type[BaseAIProvider]] = {
    "openai": OpenAIProvider,
    "anthropic": AnthropicProvider,
}


@lru_cache(maxsize=1)
def _build_provider() -> BaseAIProvider:
    provider_key = settings.ai_provider.lower()
    provider_class = _REGISTRY.get(provider_key)
    if not provider_class:
        available = list(_REGISTRY.keys())
        raise ValueError(
            f"Unknown AI provider '{provider_key}'. Available: {available}"
        )
    instance = provider_class()
    logger.info("ai_provider_initialized", provider=provider_key)
    return instance


class AIProviderFactory:
    @staticmethod
    def get() -> BaseAIProvider:
        """Return the configured AI provider singleton."""
        return _build_provider()

    @staticmethod
    def reset() -> None:
        """
        Clear the cached provider.
        Useful in tests to swap providers between test cases.
        """
        _build_provider.cache_clear()
