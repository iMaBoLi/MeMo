import asyncio

import pytest

from memo.ai import download, engine
from memo.ai.client import LLMClient
from memo.settings.config import load_settings


def test_recordings_go_to_the_local_transcriber():
    class Speech:
        async def transcribe(self, wav, language):
            return f"{wav} {language}"

    client = LLMClient("http://unused/v1/", "", "m", transcriber=Speech())
    assert asyncio.run(client.transcribe("UklGR", "Persian")) == "UklGR Persian"


def test_old_model_spellings_still_work(monkeypatch):
    monkeypatch.setenv("LOCAL_MODEL", "holo-3.1:9b")
    assert load_settings().local_model == "holo-3.1-9b"


def test_engine_package_matches_the_computer(monkeypatch):
    monkeypatch.setattr(engine.sys, "platform", "win32")
    monkeypatch.setattr(engine.platform, "machine", lambda: "AMD64")
    assert engine.package(False)[0].endswith("win-cpu-x64.zip")
    assert engine.package(True)[0].endswith("win-vulkan-x64.zip")
    monkeypatch.setattr(engine.sys, "platform", "darwin")
    monkeypatch.setattr(engine.platform, "machine", lambda: "x86_64")
    with pytest.raises(engine.EngineError, match="does not support"):
        engine.package(False)


def test_damaged_engine_download_is_rejected(tmp_path, monkeypatch):
    class Response:
        status_code = 200
        headers: dict = {}

        def __enter__(self):
            return self

        def __exit__(self, *_):
            return False

        def raise_for_status(self):
            pass

        def iter_bytes(self, _):
            yield b"not the engine"

    monkeypatch.setattr(download.httpx, "stream", lambda *a, **k: Response())
    with pytest.raises(download.DownloadError, match="damaged"):
        engine.ensure_engine(tmp_path, False, lambda count: None)


def test_local_models_are_the_default(monkeypatch):
    monkeypatch.delenv("MEMO_AI", raising=False)
    monkeypatch.setenv("LLM_MODEL", "gemini-helium")  # left over from the online setup
    settings = load_settings()
    assert settings.local
    assert not settings.llm_base_url  # set when the local engine starts
    assert settings.llm_model == "memo-assistant"


def test_a_refused_connection_is_tried_once_more(monkeypatch):
    import asyncio

    import httpx

    from memo.ai import client

    monkeypatch.setattr(client, "CONNECT_DELAY", 0)
    seen = []

    def answer(request):
        seen.append(request)
        if len(seen) == 1:
            raise httpx.ConnectError("refused", request=request)
        return httpx.Response(200, json={"choices": [{"message": {"content": "hi"}}]})

    llm = client.LLMClient("http://x/v1", "", "m", transport=httpx.MockTransport(answer))
    assert asyncio.run(llm.complete([], []))["content"] == "hi"
    assert len(seen) == 2
