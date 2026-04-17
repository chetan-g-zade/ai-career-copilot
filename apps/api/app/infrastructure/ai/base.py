"""
AI Provider abstraction.

All providers implement BaseAIProvider.
New providers (Gemini, Mistral, etc.) only need to implement `complete()`.
"""

from __future__ import annotations

from abc import ABC, abstractmethod


class BaseAIProvider(ABC):
    """
    Abstract base for all LLM provider implementations.

    The only method concrete providers must implement is `complete()`.
    Higher-level methods (parse_resume, match_job, etc.) are built on
    top of it in the application layer using prompt templates.
    """

    @abstractmethod
    async def complete(
        self,
        system_prompt: str,
        user_message: str,
        *,
        model: str | None = None,
        temperature: float = 0.1,
        max_tokens: int = 4096,
    ) -> str:
        """
        Send a chat completion request and return the response text.

        Args:
            system_prompt:  The system/instruction message.
            user_message:   The user/content message.
            model:          Override the default model for this call.
            temperature:    Sampling temperature (0.0–1.0). Low = deterministic.
            max_tokens:     Maximum tokens in the response.

        Returns:
            Raw response string from the model.

        Raises:
            ExternalServiceError — if the provider returns an error.
        """
        ...

    @property
    @abstractmethod
    def provider_name(self) -> str:
        """Human-readable provider name for logging."""
        ...
