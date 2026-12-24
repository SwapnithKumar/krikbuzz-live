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
    client = build_llm_client(Settings(ai_provider="ollama", ollama_model="llama3.2:1b"))
    assert asyncio.run(client.generate_json("score")) == {"runs": 4}
    post.assert_awaited_once()
    body = post.await_args.kwargs["json"]
    assert body["format"] == "json" and body["model"] == "llama3.2:1b"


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
