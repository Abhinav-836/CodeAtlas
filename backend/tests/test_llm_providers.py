"""Gemini writes the AI summary, Ollama is the backup (app/services/ai/llm_client.py)."""
import asyncio

import aiohttp

from app.core import ai_limits
from app.core.config import settings
from app.services.ai.llm_client import llm_client


class FakeResponse:
    def __init__(self, status, data):
        self.status, self._data = status, data

    async def json(self):
        return self._data

    async def text(self):
        return str(self._data)

    async def __aenter__(self):
        return self

    async def __aexit__(self, *exc):
        return False


GEMINI_OK = {"candidates": [{"content": {"parts": [{"text": "Fix the leaked key first."}]}}]}
OLLAMA_OK = {"message": {"content": "From Ollama."}}


def run(monkeypatch, key, answers):
    """answers: function(url) -> FakeResponse. Returns (result, urls called)."""
    urls = []

    def fake_post(self, url, **kwargs):
        urls.append(url)
        assert key not in url or not key
        return answers(url)

    monkeypatch.setattr(settings, "GEMINI_API_KEY", key, raising=False)
    monkeypatch.setattr(aiohttp.ClientSession, "post", fake_post)
    ai_limits.reset_all()
    result = asyncio.run(llm_client.call_async("hi", system_message="Be short"))
    ai_limits.reset_all()
    return result, urls


def test_gemini_is_used_when_the_key_is_set(monkeypatch):
    result, urls = run(monkeypatch, "k3y", lambda url: FakeResponse(200, GEMINI_OK))
    assert result == {"success": True, "content": "Fix the leaked key first.", "model": settings.GEMINI_MODEL}
    assert len(urls) == 1


def test_busy_gemini_uses_the_lighter_model(monkeypatch):
    result, urls = run(
        monkeypatch, "k3y",
        lambda url: FakeResponse(200, GEMINI_OK) if settings.GEMINI_BACKUP_MODEL in url else FakeResponse(503, {}),
    )
    assert result["success"] and result["model"] == settings.GEMINI_BACKUP_MODEL
    assert len(urls) == 2


def test_ollama_takes_over_when_gemini_fails(monkeypatch):
    result, urls = run(
        monkeypatch, "k3y",
        lambda url: FakeResponse(429, {}) if "googleapis" in url else FakeResponse(200, OLLAMA_OK),
    )
    assert result["success"] and result["content"] == "From Ollama."
    assert len(urls) == 3


def test_without_a_key_only_ollama_is_called(monkeypatch):
    result, urls = run(monkeypatch, "", lambda url: FakeResponse(200, OLLAMA_OK))
    assert result["content"] == "From Ollama."
    assert all("googleapis" not in u for u in urls)
