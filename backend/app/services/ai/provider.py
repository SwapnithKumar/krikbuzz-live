"""Unified async LLM provider layer with local Ollama and optional cloud providers.

Switch providers anytime with a single env var:
    AI_PROVIDER=ollama   # default, Gemini fallback requires explicit opt-in
    AI_PROVIDER=groq     # uses GROQ_API_KEY + GROQ_MODEL (free tier, super fast)
    AI_PROVIDER=gemini   # uses GEMINI_API_KEY + GEMINI_MODEL
    AI_PROVIDER=auto     # prefers Groq if GROQ_API_KEY is set, else Gemini, else deterministic
    AI_PROVIDER=none     # forces deterministic fallbacks only
"""

from __future__ import annotations

import json
import logging
from typing import Any, Protocol

import httpx

from app.core.config import Settings, get_settings
from app.services.ai.gemini import GeminiClient

logger = logging.getLogger(__name__)


class LLMClient(Protocol):
    model: str

    @property
    def is_configured(self) -> bool: ...

    @property
    def provider_label(self) -> str: ...

    async def generate_text(
        self,
        prompt: str,
        *,
        system_instruction: str | None = None,
        temperature: float = 0.4,
        max_output_tokens: int = 180,
        timeout: float | None = None,
        json_mode: bool = False,
    ) -> str | None: ...

    async def generate_json(
        self,
        prompt: str,
        *,
        system_instruction: str | None = None,
        temperature: float = 0.0,
        max_output_tokens: int = 120,
        timeout: float | None = None,
    ) -> dict[str, Any] | None: ...

    async def aclose(self) -> None: ...


class JsonGeneration:
    """Parse structured output consistently across chat providers."""

    async def generate_text(self, prompt: str, **kwargs: Any) -> str | None:
        raise NotImplementedError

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


class OllamaClient(JsonGeneration):
    def __init__(self, cfg: Settings) -> None:
        self.url = cfg.ollama_url.rstrip("/") + "/api/chat"
        self.model = cfg.ollama_model
        self.default_timeout = cfg.ollama_timeout_seconds
        self.fallback = (
            GeminiClient(api_key=cfg.gemini_api_key, model=cfg.gemini_model)
            if cfg.gemini_fallback and cfg.gemini_api_key.strip() else None
        )
        self._client: httpx.AsyncClient | None = None

    def _get_client(self) -> httpx.AsyncClient:
        if self._client is None or self._client.is_closed:
            self._client = httpx.AsyncClient()
        return self._client

    @property
    def is_configured(self) -> bool:
        return bool(self.model.strip())

    @property
    def provider_label(self) -> str:
        return f"ollama:{self.model}"

    async def generate_text(
        self, prompt: str, *, system_instruction: str | None = None,
        temperature: float = 0.4, max_output_tokens: int = 180,
        timeout: float | None = None, json_mode: bool = False,
    ) -> str | None:
        messages = []
        if system_instruction:
            messages.append({"role": "system", "content": system_instruction})
        messages.append({"role": "user", "content": prompt})
        body: dict[str, Any] = {
            "model": self.model,
            "messages": messages,
            "stream": False,
            "options": {"temperature": temperature, "num_predict": max_output_tokens},
        }
        if "qwen3" in self.model.lower():
            body["think"] = False
        if json_mode:
            body["format"] = "json"
        try:
            client = self._get_client()
            response = await client.post(
                self.url, json=body, timeout=timeout or self.default_timeout
            )
            response.raise_for_status()
            content = response.json()["message"]["content"]
            if isinstance(content, str) and content.strip():
                return content.strip()
        except (httpx.HTTPError, ValueError, KeyError, TypeError) as exc:
            logger.warning("Ollama request failed (%s)", type(exc).__name__)
        if self.fallback:
            return await self.fallback.generate_text(
                prompt, system_instruction=system_instruction, temperature=temperature,
                max_output_tokens=max_output_tokens, timeout=timeout, json_mode=json_mode,
            )
        return None

    async def aclose(self) -> None:
        if self._client is not None and not self._client.is_closed:
            await self._client.aclose()
        if self.fallback is not None:
            await self.fallback.aclose()


class GroqClient(JsonGeneration):
    """Async Groq REST client (OpenAI-compatible chat completions API)."""

    BASE_URL = "https://api.groq.com/openai/v1/chat/completions"

    def __init__(
        self,
        api_key: str | None = None,
        model: str | None = None,
        timeout_seconds: float | None = None,
        fallback: LLMClient | None = None,
    ) -> None:
        settings = get_settings()
        self.api_key = (api_key if api_key is not None else settings.groq_api_key).strip()
        self.model = (model if model is not None else settings.groq_model).strip()
        self.default_timeout = (
            timeout_seconds if timeout_seconds is not None else settings.ai_timeout_seconds
        )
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
        return f"groq:{self.model}"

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

        messages: list[dict[str, str]] = []
        if system_instruction:
            messages.append({"role": "system", "content": system_instruction})
        messages.append({"role": "user", "content": prompt})

        is_reasoning_model = "gpt-oss" in self.model.lower()
        body: dict[str, Any] = {
            "model": self.model,
            "messages": messages,
            "temperature": temperature,
            "max_tokens": max(max_output_tokens, 256) if is_reasoning_model else max_output_tokens,
        }
        if is_reasoning_model:
            body["reasoning_effort"] = "low"
        if json_mode:
            body["response_format"] = {"type": "json_object"}

        try:
            client = self._get_client()
            response = await client.post(
                self.BASE_URL,
                headers={
                    "Authorization": f"Bearer {self.api_key}",
                    "Content-Type": "application/json",
                },
                json=body,
                timeout=timeout or self.default_timeout,
            )
            if response.status_code != 200:
                logger.warning(
                    "Groq API returned non-200 status",
                    extra={"fields": {"status_code": response.status_code, "model": self.model}},
                )
            else:
                data = response.json()
                choices = data.get("choices") or []
                if choices:
                    content = str(choices[0].get("message", {}).get("content") or "").strip()
                    if content:
                        return content
        except httpx.TimeoutException:
            logger.warning("Groq API request timed out", extra={"fields": {"model": self.model}})
        except Exception as exc:
            logger.warning(
                "Groq API call failed; falling back",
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

    async def aclose(self) -> None:
        if self._client is not None and not self._client.is_closed:
            await self._client.aclose()
        if self.fallback is not None:
            await self.fallback.aclose()

class NoOpLLMClient:
    """Explicitly disables remote LLM calls and always triggers deterministic fallbacks."""

    model = "none"

    @property
    def is_configured(self) -> bool:
        return False

    @property
    def provider_label(self) -> str:
        return "deterministic"

    async def generate_text(self, *_args: Any, **_kwargs: Any) -> str | None:
        return None

    async def generate_json(self, *_args: Any, **_kwargs: Any) -> dict[str, Any] | None:
        return None

    async def aclose(self) -> None:
        return None


def build_llm_client(
    settings: Settings | None = None, *, provider: str | None = None
) -> LLMClient:
    cfg = settings or get_settings()
    choice = (provider or cfg.ai_provider).lower().strip()

    if choice == "ollama":
        return OllamaClient(cfg)
    if choice == "none":
        return NoOpLLMClient()
    ollama_fallback = OllamaClient(cfg) if cfg.ollama_model.strip() else None
    gemini_fallback = (
        GeminiClient(
            api_key=cfg.gemini_api_key,
            model=cfg.gemini_model,
            fallback=ollama_fallback,
        )
        if cfg.gemini_api_key.strip()
        else ollama_fallback
    )
    if choice == "groq":
        return GroqClient(
            api_key=cfg.groq_api_key,
            model=cfg.groq_model,
            timeout_seconds=cfg.ai_timeout_seconds,
            fallback=gemini_fallback,
        )
    if choice == "gemini":
        return GeminiClient(
            api_key=cfg.gemini_api_key,
            model=cfg.gemini_model,
            fallback=ollama_fallback,
        )

    # auto: Groq -> Gemini -> Ollama -> deterministic
    if cfg.groq_api_key.strip():
        return GroqClient(
            api_key=cfg.groq_api_key,
            model=cfg.groq_model,
            timeout_seconds=cfg.ai_timeout_seconds,
            fallback=gemini_fallback,
        )
    if cfg.gemini_api_key.strip():
        return GeminiClient(
            api_key=cfg.gemini_api_key,
            model=cfg.gemini_model,
            fallback=ollama_fallback,
        )
    return NoOpLLMClient()
