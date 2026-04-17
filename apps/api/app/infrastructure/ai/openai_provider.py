"""
OpenAI provider implementation.

Uses the OpenAI Chat Completions API via httpx (no openai SDK dependency —
keeps the container lean and avoids SDK version conflicts).

Retry strategy:
    - 3 attempts total
    - Exponential backoff: 1s, 2s, 4s
    - Retries on: 429 (rate limit), 500, 502, 503, 504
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

_OPENAI_API_URL = "https://api.openai.com/v1/chat/completions"
_RETRYABLE_STATUS_CODES = {429, 500, 502, 503, 504}


class _RetryableHTTPError(Exception):
    """Raised on retryable HTTP status codes."""


class OpenAIProvider(BaseAIProvider):
    def __init__(self) -> None:
        self._api_key = settings.openai_api_key
        self._default_model = settings.ai_model_fast
        self._timeout = settings.ai_request_timeout

    @property
    def provider_name(self) -> str:
        return "openai"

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
            "temperature": temperature,
            "max_tokens": max_tokens,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_message},
            ],
        }

        headers = {
            "Authorization": f"Bearer {self._api_key}",
            "Content-Type": "application/json",
        }

        try:
            async with httpx.AsyncClient(timeout=self._timeout) as client:
                response = await client.post(
                    _OPENAI_API_URL,
                    json=payload,
                    headers=headers,
                )
        except httpx.TimeoutException as exc:
            raise ExternalServiceError(
                f"OpenAI request timed out after {self._timeout}s"
            ) from exc
        except httpx.RequestError as exc:
            raise ExternalServiceError(
                f"OpenAI request failed: {exc}"
            ) from exc

        if response.status_code in _RETRYABLE_STATUS_CODES:
            logger.warning(
                "openai_retryable_error",
                status_code=response.status_code,
                model=resolved_model,
            )
            raise _RetryableHTTPError(f"HTTP {response.status_code}")

        if response.status_code != 200:
            raise ExternalServiceError(
                f"OpenAI returned HTTP {response.status_code}: {response.text[:200]}"
            )

        data = response.json()
        try:
            content: str = data["choices"][0]["message"]["content"]
        except (KeyError, IndexError) as exc:
            raise ExternalServiceError(
                f"Unexpected OpenAI response shape: {data}"
            ) from exc

        logger.info(
            "openai_completion",
            model=resolved_model,
            prompt_tokens=data.get("usage", {}).get("prompt_tokens"),
            completion_tokens=data.get("usage", {}).get("completion_tokens"),
        )
        return content
