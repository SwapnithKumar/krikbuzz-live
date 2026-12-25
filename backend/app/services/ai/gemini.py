"""Lightweight async Google Gemini REST client using httpx (no fragile SDK dependency)."""

from __future__ import annotations

import json
import logging
from typing import Any

import httpx

from app.core.config import get_settings

logger = logging.getLogger(__name__)


class GeminiClient:
    """Calls Gemini generateContent with strict timeouts and safe failure handling."""

    BASE_URL = "https://generativelanguage.googleapis.com/v1beta/models"

    def __init__(
        self,
        api_key: str | None = None,
        model: str | None = None,
        fallback: Any | None = None,
    ) -> None:
        settings = get_settings()
        self.api_key = (api_key if api_key is not None else settings.gemini_api_key).strip()
        self.model = (model if model is not None else settings.gemini_model).strip()
        self.default_timeout = settings.gemini_timeout_seconds
        self.fallback = fallback
        self._client: httpx.AsyncClient | None = None

    def _get_client(self) -> httpx.AsyncClient:
        if self._client is None or self._client.is_closed:
            self._client = httpx.AsyncClient()
        return self._client

    @property
    def is_configured(self) -> bool:
        return bool(self.api_key)

    @property
    def provider_label(self) -> str:
        return f"gemini:{self.model}"

    async def generate_text(
        self,
        prompt: str,
        *,
        system_instruction: str | None = None,
        temperature: float = 0.4,
        max_output_tokens: int = 180,
        timeout: float | None = None,
        json_mode: bool = False,
    ) -> str | None:
        if not self.is_configured:
            if self.fallback is not None:
                return await self.fallback.generate_text(
                    prompt,
                    system_instruction=system_instruction,
                    temperature=temperature,
                    max_output_tokens=max_output_tokens,
                    timeout=timeout,
                    json_mode=json_mode,
                )
            return None

        url = f"{self.BASE_URL}/{self.model}:generateContent"
        body: dict[str, Any] = {
            "contents": [{"role": "user", "parts": [{"text": prompt}]}],
            "generationConfig": {
                "temperature": temperature,
                "maxOutputTokens": max_output_tokens,
            },
        }
        if system_instruction:
            body["systemInstruction"] = {"parts": [{"text": system_instruction}]}
        if json_mode:
            body["generationConfig"]["responseMimeType"] = "application/json"

        try:
            client = self._get_client()
            response = await client.post(
                url,
                params={"key": self.api_key},
                json=body,
                timeout=timeout or self.default_timeout,
            )
            if response.status_code != 200:
                logger.warning(
                    "Gemini API returned non-200 status",
                    extra={"fields": {"status_code": response.status_code, "model": self.model}},
                )
            else:
                data = response.json()
                candidates = data.get("candidates") or []
                if candidates:
                    parts = candidates[0].get("content", {}).get("parts") or []
                    text = "".join(str(p.get("text", "")) for p in parts).strip()
                    if text:
                        return text
        except httpx.TimeoutException:
            logger.warning("Gemini API request timed out", extra={"fields": {"model": self.model}})
        except Exception as exc:
            logger.warning(
                "Gemini API call failed; falling back",
                extra={"fields": {"error": type(exc).__name__}},
            )
        if self.fallback is not None:
            return await self.fallback.generate_text(
                prompt,
                system_instruction=system_instruction,
                temperature=temperature,
                max_output_tokens=max_output_tokens,
                timeout=timeout,
                json_mode=json_mode,
            )
        return None

    async def generate_json(
        self,
        prompt: str,
        *,
        system_instruction: str | None = None,
        temperature: float = 0.0,
        max_output_tokens: int = 120,
        timeout: float | None = None,
    ) -> dict[str, Any] | None:
        raw = await self.generate_text(
            prompt,
            system_instruction=system_instruction,
            temperature=temperature,
            max_output_tokens=max_output_tokens,
            timeout=timeout,
            json_mode=True,
        )
        if not raw:
            return None
        cleaned = raw.strip()
        if cleaned.startswith("```"):
            cleaned = cleaned.strip("`").lstrip("json").strip()
        try:
            parsed = json.loads(cleaned)
            return parsed if isinstance(parsed, dict) else None
        except json.JSONDecodeError:
            return None

    async def aclose(self) -> None:
        if self._client is not None and not self._client.is_closed:
            await self._client.aclose()
        if self.fallback is not None:
            await self.fallback.aclose()
