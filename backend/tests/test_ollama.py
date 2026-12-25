import asyncio
from unittest.mock import AsyncMock

import httpx

from app.core.config import Settings
from app.services.ai.provider import build_llm_client


def test_local_json(monkeypatch):
    response = httpx.Response(200, request=httpx.Request("POST", "http://ollama/api/chat"),
                              json={"message": {"content": '{"runs":4}'}})
    post = AsyncMock(return_value=response)
    monkeypatch.setattr(httpx.AsyncClient, "post", post)
    client = build_llm_client(Settings(ai_provider="ollama", ollama_model="gemma3:1b"))
    assert asyncio.run(client.generate_json("score")) == {"runs": 4}
    post.assert_awaited_once()
    body = post.await_args.kwargs["json"]
    assert body["format"] == "json" and body["model"] == "gemma3:1b"
    assert "think" not in body


def test_qwen3_disables_thinking(monkeypatch):
    response = httpx.Response(200, request=httpx.Request("POST", "http://ollama/api/chat"),
                              json={"message": {"content": "Shot!"}})
    post = AsyncMock(return_value=response)
    monkeypatch.setattr(httpx.AsyncClient, "post", post)
    client = build_llm_client(Settings(ai_provider="ollama", ollama_model="qwen3:1.7b"))
    assert asyncio.run(client.generate_text("ball")) == "Shot!"
    body = post.await_args.kwargs["json"]
    assert body["model"] == "qwen3:1.7b" and body["think"] is False


def test_cloud_requires_opt_in(monkeypatch):
    post = AsyncMock(side_effect=httpx.ConnectError("offline"))
    monkeypatch.setattr(httpx.AsyncClient, "post", post)
    cloud = AsyncMock(return_value="fallback")
    monkeypatch.setattr("app.services.ai.gemini.GeminiClient.generate_text", cloud)
    for enabled in (False, True):
        cfg = Settings(ai_provider="ollama", gemini_fallback=enabled, gemini_api_key="fake")
        result = asyncio.run(build_llm_client(cfg).generate_text("score"))
        assert result == ("fallback" if enabled else None)
        assert cloud.await_count == int(enabled)


def test_hybrid_background_provider_split():
    cfg = Settings(
        ai_provider="auto",
        ai_background_provider="ollama",
        ollama_model="gemma3:1b",
        groq_api_key="gsk_test",
    )
    primary = build_llm_client(cfg)
    background = build_llm_client(cfg, provider=cfg.ai_background_provider)
    assert primary.provider_label.startswith("groq:")
    assert background.provider_label == "ollama:gemma3:1b"


def test_cloud_failure_falls_back_to_ollama(monkeypatch):
    async def fake_post(self, url, **kwargs):
        if "groq.com" in str(url):
            return httpx.Response(429, request=httpx.Request("POST", url))
        return httpx.Response(
            200,
            request=httpx.Request("POST", url),
            json={"message": {"content": "ollama-fallback-ok"}},
        )

    monkeypatch.setattr(httpx.AsyncClient, "post", fake_post)
    cfg = Settings(ai_provider="groq", groq_api_key="gsk_test", ollama_model="gemma3:1b")
    client = build_llm_client(cfg)
    assert asyncio.run(client.generate_text("hello")) == "ollama-fallback-ok"


def test_three_step_groq_gemini_ollama_fallback(monkeypatch):
    calls: list[str] = []

    async def fake_post(self, url, **kwargs):
        s = str(url)
        calls.append(s)
        if "groq.com" in s:
            return httpx.Response(429, request=httpx.Request("POST", url))
        if "generativelanguage.googleapis.com" in s:
            return httpx.Response(503, request=httpx.Request("POST", url))
        return httpx.Response(
            200,
            request=httpx.Request("POST", url),
            json={"message": {"content": "ollama-3step-ok"}},
        )

    monkeypatch.setattr(httpx.AsyncClient, "post", fake_post)
    cfg = Settings(
        ai_provider="auto",
        groq_api_key="gsk_test",
        gemini_api_key="gem_test",
        ollama_model="gemma3:1b",
    )
    client = build_llm_client(cfg)
    assert asyncio.run(client.generate_text("hello")) == "ollama-3step-ok"
    assert len(calls) == 3
    assert "groq.com" in calls[0]
    assert "generativelanguage.googleapis.com" in calls[1]
    assert "/api/chat" in calls[2]
