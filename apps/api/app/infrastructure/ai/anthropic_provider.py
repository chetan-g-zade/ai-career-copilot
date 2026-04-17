"""
Anthropic (Claude) provider implementation.

Uses the Anthropic Messages API via httpx.
Maps system_prompt → system parameter, user_message → messages[0].

Retry strategy mirrors OpenAIProvider (3 attempts, exponential backoff).
"""

from __future__ import annotations

import httpx
from tenacity import (
    retry,
    retry_if_exception_type,
    stop_after_attempt,
    wait_exponential,
)

from app.infrastructure.ai.base import BaseAIProvider
from app.infrastructure.config import settings
from app.infrastructure.logging import get_logger
from app.presentation.exceptions import ExternalServiceError

logger = get_logger(__name__)

_ANTHROPIC_API_URL = "https://api.anthropic.com/v1/messages"
_ANTHROPIC_VERSION = "2023-06-01"
_RETRYABLE_STATUS_CODES = {429, 500, 502, 503, 504}


class _RetryableHTTPError(Exception):
    pass


class AnthropicProvider(BaseAIProvider):
    def __init__(self) -> None:
        self._api_key = settings.anthropic_api_key
        self._default_model = "claude-haiku-4-5-20251001"
        self._timeout = settings.ai_request_timeout

    @property
    def provider_name(self) -> str:
        return "anthropic"

    @retry(
        retry=retry_if_exception_type(_RetryableHTTPError),
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=1, max=8),
        reraise=True,
    )
    async def complete(
        self,
        system_prompt: str,
        user_message: str,
        *,
        model: str | None = None,
        temperature: float = 0.1,
        max_tokens: int = 4096,
    ) -> str:
        resolved_model = model or self._default_model

        payload = {
            "model": resolved_model,
            "max_tokens": max_tokens,
            "temperature": temperature,
            "system": system_prompt,
            "messages": [
                {"role": "user", "content": user_message},
            ],
        }

        headers = {
            "x-api-key": self._api_key,
            "anthropic-version": _ANTHROPIC_VERSION,
            "Content-Type": "application/json",
        }

        try:
            async with httpx.AsyncClient(timeout=self._timeout) as client:
                response = await client.post(
                    _ANTHROPIC_API_URL,
                    json=payload,
                    headers=headers,
                )
        except httpx.TimeoutException as exc:
            raise ExternalServiceError(
                f"Anthropic request timed out after {self._timeout}s"
            ) from exc
        except httpx.RequestError as exc:
            raise ExternalServiceError(
                f"Anthropic request failed: {exc}"
            ) from exc

        if response.status_code in _RETRYABLE_STATUS_CODES:
            logger.warning(
                "anthropic_retryable_error",
                status_code=response.status_code,
                model=resolved_model,
            )
            raise _RetryableHTTPError(f"HTTP {response.status_code}")

        if response.status_code != 200:
            raise ExternalServiceError(
                f"Anthropic returned HTTP {response.status_code}: {response.text[:200]}"
            )

        data = response.json()
        try:
            content: str = data["content"][0]["text"]
        except (KeyError, IndexError) as exc:
            raise ExternalServiceError(
                f"Unexpected Anthropic response shape: {data}"
            ) from exc

        logger.info(
            "anthropic_completion",
            model=resolved_model,
            input_tokens=data.get("usage", {}).get("input_tokens"),
            output_tokens=data.get("usage", {}).get("output_tokens"),
        )
        return content
