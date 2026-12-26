import time

import httpx
import pytest

from memo import config, controller, download
from memo.models import CATALOG


@pytest.fixture(autouse=True)
def data_dir(tmp_path, monkeypatch):
    monkeypatch.setenv("MEMO_DATA_DIR", str(tmp_path))
    for key in config.SAVED:
        monkeypatch.delenv(key, raising=False)
    return tmp_path


def test_first_run_lists_the_engine_and_both_models():
    state = controller.Controller().poll()
    assert state["phase"] == "setup"
    assert len(state["needs"]) == 3


def test_saved_settings_change_what_is_needed():
    config.save({"LOCAL_MODEL": "qwen3.5-2b", "MEMO_LANGUAGE": "English", "PATH": "no"})
    settings = config.load_settings()
    assert [model.id for model in controller.wanted_models(settings)] == [
        "qwen3.5-2b",
        "whisper-small",
    ]
    assert "PATH" not in config.read_saved()


def test_online_mode_without_a_key_explains_itself():
    config.save({"MEMO_AI": "gemini"})
    app = controller.Controller()
    app.install()
    for _ in range(100):
        if app.poll()["phase"] == "error":
            break
        time.sleep(0.05)
    assert "Gemini API key" in app.poll()["error"]


def test_interrupted_download_resumes(tmp_path, monkeypatch):
    class Response:
        status_code = 206

        def __enter__(self):
            return self

        def __exit__(self, *_):
            return False

        def raise_for_status(self):
            pass

        def iter_bytes(self, _):
            yield b"world"

    seen = {}

    def stream(method, url, headers, **_):
        seen.update(headers)
        return Response()

    monkeypatch.setattr(httpx, "stream", stream)
    (tmp_path / "file.partial").write_bytes(b"hello ")
    counted = []
    download.download("http://x", tmp_path / "file", counted.append)
    assert (tmp_path / "file").read_bytes() == b"hello world"
    assert seen == {"Range": "bytes=6-"} and sum(counted) == 11


def test_catalog_urls_are_pinned():
    for model in CATALOG.values():
        assert model.revision in model.url(model.files[0][0])
