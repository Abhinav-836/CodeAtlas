"""Groq writes the AI summary, then Gemini, then Ollama (app/services/ai/llm_client.py)."""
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


GROQ_OK = {"choices": [{"message": {"content": "Fix the leaked key first."}}]}
GEMINI_OK = {"candidates": [{"content": {"parts": [{"text": "From Gemini."}]}}]}
OLLAMA_OK = {"message": {"content": "From Ollama."}}


def run(monkeypatch, answers, groq="", gemini=""):
    """answers: function(url, model) -> FakeResponse. Returns (result, calls)."""
    calls = []

    def fake_post(self, url, **kwargs):
        for key in (groq, gemini):
            assert not key or key not in url
        model = kwargs["json"].get("model", "")
        calls.append((url, model, kwargs))
        return answers(url, model)

    monkeypatch.setattr(settings, "GROQ_API_KEY", groq, raising=False)
    monkeypatch.setattr(settings, "GEMINI_API_KEY", gemini, raising=False)
    monkeypatch.setattr(aiohttp.ClientSession, "post", fake_post)
    ai_limits.reset_all()
    result = asyncio.run(llm_client.call_async("hi", system_message="Be short"))
    ai_limits.reset_all()
    return result, calls


def test_groq_is_used_when_the_key_is_set(monkeypatch):
    result, calls = run(monkeypatch, lambda url, model: FakeResponse(200, GROQ_OK), groq="k3y", gemini="other")
    assert result == {"success": True, "content": "Fix the leaked key first.", "model": "openai/gpt-oss-120b"}
    assert len(calls) == 1
    url, _, kwargs = calls[0]
    assert url == "https://api.groq.com/openai/v1/chat/completions"
    assert kwargs["headers"] == {"Authorization": "Bearer k3y"}
    assert [m["role"] for m in kwargs["json"]["messages"]] == ["system", "user"]


def test_busy_groq_uses_the_lighter_model(monkeypatch):
    result, calls = run(
        monkeypatch,
        lambda url, model: FakeResponse(200, GROQ_OK) if model == settings.GROQ_BACKUP_MODEL else FakeResponse(429, {}),
        groq="k3y",
    )
    assert result["success"] and result["model"] == settings.GROQ_BACKUP_MODEL
    assert len(calls) == 2


def test_gemini_takes_over_when_groq_fails(monkeypatch):
    result, calls = run(
        monkeypatch,
        lambda url, model: FakeResponse(200, GEMINI_OK) if "googleapis" in url else FakeResponse(401, {}),
        groq="k3y", gemini="other",
    )
    assert result["content"] == "From Gemini." and result["model"] == settings.GEMINI_MODEL
    assert len(calls) == 3


def test_ollama_is_the_last_resort(monkeypatch):
    result, calls = run(
        monkeypatch,
        lambda url, model: FakeResponse(200, OLLAMA_OK) if url.endswith("/api/chat") else FakeResponse(429, {}),
        groq="k3y", gemini="other",
    )
    assert result["success"] and result["content"] == "From Ollama."
    assert len(calls) == 5


def test_without_keys_only_ollama_is_called(monkeypatch):
    result, calls = run(monkeypatch, lambda url, model: FakeResponse(200, OLLAMA_OK))
    assert result["content"] == "From Ollama."
    assert [url.endswith("/api/chat") for url, _, _ in calls] == [True]
