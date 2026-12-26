import asyncio

import pytest

from memo.config import load_settings
from memo.llm import engine
from memo.llm.client import LLMClient


def test_recordings_go_to_the_local_transcriber():
    class Speech:
        async def transcribe(self, wav, language):
            return f"{wav} {language}"

    client = LLMClient("http://unused/v1/", "", "m", transcriber=Speech())
    assert asyncio.run(client.transcribe("UklGR", "Persian")) == "UklGR Persian"


def test_both_spellings_of_a_model_name_work():
    assert engine.find_model("qwen3.5:2b") == engine.find_model("qwen3.5-2b")
    with pytest.raises(engine.EngineError, match="Unknown LOCAL_MODEL"):
        engine.find_model("llama")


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
        headers: dict = {}

        def __enter__(self):
            return self

        def __exit__(self, *_):
            return False

        def raise_for_status(self):
            pass

        def iter_bytes(self, _):
            yield b"not the engine"

    monkeypatch.setattr(engine.httpx, "stream", lambda *a, **k: Response())
    with pytest.raises(engine.EngineError, match="damaged"):
        engine.ensure_engine(tmp_path, gpu=False)


def test_local_models_are_the_default(monkeypatch):
    monkeypatch.delenv("MEMO_AI", raising=False)
    monkeypatch.setenv("LLM_MODEL", "gemini-helium")  # left over from the online setup
    settings = load_settings()
    assert settings.local
    assert not settings.llm_base_url  # set when the local engine starts
    assert settings.llm_model == "memo-assistant"
