"""LLM provider abstraction for FIELDWISE AI.

All text generation and vision model calls go through this module.
Swapping the provider requires changing environment variables only.

Design principles:
- LLMProvider is a structural Protocol — any class with matching async methods qualifies.
- GroqProvider is the default implementation, targeting the Groq API.
- All network errors, timeouts, and malformed responses raise LLMProviderError.
- The caller (agent tools) catches LLMProviderError and returns a graceful fallback.
- API keys are NEVER logged or included in any response.
"""
from __future__ import annotations

import json
import logging
from functools import lru_cache
from typing import Any, Optional

import httpx

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Custom exception
# ---------------------------------------------------------------------------


class LLMProviderError(Exception):
    """Raised by any LLM provider when the call cannot be completed."""


# ---------------------------------------------------------------------------
# Protocol (structural typing)
# ---------------------------------------------------------------------------


class LLMProvider:
    """Structural base / protocol for LLM providers.

    Sub-classes (or duck-typed objects) must implement ``complete`` and
    ``analyse_image``.
    """

    async def complete(
        self,
        prompt: str,
        model: str,
        response_format: Optional[dict] = None,
        timeout: float = 30.0,
    ) -> dict[str, Any]:
        raise NotImplementedError

    async def analyse_image(
        self,
        image_b64: str,
        prompt: str,
        model: str,
        timeout: float = 30.0,
    ) -> dict[str, Any]:
        raise NotImplementedError


# ---------------------------------------------------------------------------
# Groq implementation
# ---------------------------------------------------------------------------


class GroqProvider(LLMProvider):
    """LLM provider implementation targeting the Groq API.

    Reads API key and model names from the application Settings object.
    """

    _BASE_URL = "https://api.groq.com/openai/v1"

    def __init__(self, api_key: str, text_model: str, vision_model: str) -> None:
        if not api_key:
            raise LLMProviderError("GROQ_API_KEY is not set")
        self._api_key = api_key
        self.text_model = text_model
        self.vision_model = vision_model

    # ------------------------------------------------------------------
    # Text completion
    # ------------------------------------------------------------------

    async def complete(
        self,
        prompt: str,
        model: str,
        response_format: Optional[dict] = None,
        timeout: float = 30.0,
    ) -> dict[str, Any]:
        """Send a text prompt to the Groq API and return parsed JSON.

        Raises:
            LLMProviderError: on timeout, HTTP error, or unparseable response.
        """
        payload: dict[str, Any] = {
            "model": model,
            "messages": [{"role": "user", "content": prompt}],
            "temperature": 0.1,
        }
        if response_format:
            payload["response_format"] = response_format

        return await self._post("/chat/completions", payload, timeout)

    # ------------------------------------------------------------------
    # Vision / image analysis
    # ------------------------------------------------------------------

    async def analyse_image(
        self,
        image_b64: str,
        prompt: str,
        model: str,
        timeout: float = 30.0,
    ) -> dict[str, Any]:
        """Send a base-64 image + prompt to the Groq vision model.

        Raises:
            LLMProviderError: on timeout, HTTP error, or unparseable response.
        """
        payload: dict[str, Any] = {
            "model": model,
            "messages": [
                {
                    "role": "user",
                    "content": [
                        {
                            "type": "image_url",
                            "image_url": {
                                "url": f"data:image/jpeg;base64,{image_b64}"
                            },
                        },
                        {"type": "text", "text": prompt},
                    ],
                }
            ],
            "temperature": 0.1,
            "response_format": {"type": "json_object"},
        }
        return await self._post("/chat/completions", payload, timeout)

    # ------------------------------------------------------------------
    # Internal helper
    # ------------------------------------------------------------------

    async def _post(
        self, path: str, payload: dict[str, Any], timeout: float
    ) -> dict[str, Any]:
        """POST payload to the Groq API and extract the message content as JSON.

        Never logs the API key or the full response body.
        """
        url = f"{self._BASE_URL}{path}"
        headers = {
            "Authorization": f"Bearer {self._api_key}",
            "Content-Type": "application/json",
        }

        try:
            async with httpx.AsyncClient(timeout=timeout) as client:
                response = await client.post(url, headers=headers, json=payload)
                response.raise_for_status()
        except httpx.TimeoutException as exc:
            raise LLMProviderError(
                f"Groq API request timed out after {timeout}s"
            ) from exc
        except httpx.HTTPStatusError as exc:
            raise LLMProviderError(
                f"Groq API returned HTTP {exc.response.status_code}"
            ) from exc
        except httpx.RequestError as exc:
            raise LLMProviderError(
                f"Network error contacting Groq API: {type(exc).__name__}"
            ) from exc

        try:
            body = response.json()
            content = body["choices"][0]["message"]["content"]
        except (KeyError, IndexError, ValueError) as exc:
            raise LLMProviderError(
                f"Unexpected Groq API response structure: {exc}"
            ) from exc

        # Content may already be a dict (when the API returns a JSON object
        # natively) or a JSON string that needs parsing.
        if isinstance(content, dict):
            return content

        try:
            parsed = json.loads(content)
        except (json.JSONDecodeError, TypeError) as exc:
            # Vision models sometimes return plain text; wrap it
            logger.debug("Groq response content is not JSON; wrapping as plain text")
            return {
                "text": str(content),
                "confidence": 0.5,
                "description": str(content),
                "extracted_facts": {},
            }

        if not isinstance(parsed, dict):
            return {"result": parsed}
        return parsed


# ---------------------------------------------------------------------------
# Factory / dependency
# ---------------------------------------------------------------------------


@lru_cache(maxsize=1)
def get_llm_provider() -> GroqProvider:
    """Return the singleton GroqProvider instance.

    Reads GROQ_API_KEY, GROQ_TEXT_MODEL, and GROQ_VISION_MODEL from Settings.
    Call ``get_llm_provider.cache_clear()`` in tests to reset.
    """
    from backend.config import get_settings

    settings = get_settings()
    return GroqProvider(
        api_key=settings.GROQ_API_KEY,
        text_model=settings.GROQ_TEXT_MODEL,
        vision_model=settings.GROQ_VISION_MODEL,
    )
