import asyncio
import json

import httpx
import pytest

from memo.llm import ollama
from memo.llm.client import LLMClient


def test_recordings_go_to_the_local_transcriber():
    class Speech:
        async def transcribe(self, wav, language):
            return f"{wav} {language}"

    client = LLMClient("http://unused/v1/", "", "m", transcriber=Speech())
    assert asyncio.run(client.transcribe("UklGR", "Persian")) == "UklGR Persian"


def test_model_is_downloaded_once_then_configured(monkeypatch):
    calls = []
    installed = {"models": []}
    monkeypatch.setattr(ollama.httpx, "get", lambda url, **_: httpx.Response(200, json=installed))
    monkeypatch.setattr(ollama, "_stream", lambda url, path, body: calls.append((path, body)))
    ollama.ensure_model("http://x", "qwen3.5:4b")
    installed["models"] = [{"name": "qwen3.5:4b"}]
    ollama.ensure_model("http://x", "qwen3.5:4b")
    assert [path for path, _ in calls] == ["/api/pull", "/api/create", "/api/create"]
    assert json.dumps(calls[-1][1]).count("qwen3.5:4b") == 1


def test_missing_ollama_is_explained(monkeypatch):
    monkeypatch.setattr(ollama, "is_running", lambda url: False)
    monkeypatch.setattr(ollama, "find_program", lambda: None)
    with pytest.raises(ollama.OllamaError, match="ollama.com/download"):
        ollama.ensure_running("http://x")
