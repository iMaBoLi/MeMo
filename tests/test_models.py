import json
import time

import httpx
import pytest

from memo import controller
from memo.ai import custom_models, hardware
from memo.ai.models import BUILT_IN, CATALOG
from memo.settings import config


@pytest.fixture(autouse=True)
def data_dir(tmp_path, monkeypatch):
    monkeypatch.setenv("MEMO_DATA_DIR", str(tmp_path))
    computer = hardware.Hardware(15.7, 12, "", 0)
    monkeypatch.setattr(hardware, "detect", lambda: computer)
    monkeypatch.setattr(hardware, "free_disk_gb", lambda folder: 100.0)
    for key in config.SAVED:
        monkeypatch.delenv(key, raising=False)
    yield tmp_path
    for added in CATALOG.keys() - BUILT_IN:
        del CATALOG[added]


def repository(monkeypatch, files):
    siblings = [{"rfilename": name, "size": size} for name, size in files.items()]
    body = {"sha": "a" * 40, "siblings": siblings}
    reply = httpx.Response(200, json=body, request=httpx.Request("GET", "https://x"))
    monkeypatch.setattr(httpx, "get", lambda *a, **k: reply)


def test_a_model_from_hugging_face_can_be_added_used_and_removed(data_dir, monkeypatch):
    repository(monkeypatch, {"m-Q8_0.gguf": 9, "m-Q4_K_M.gguf": 5, "mmproj-F16.gguf": 2})
    app = controller.Controller()
    assert app.add_model("https://huggingface.co/someone/m-GGUF/tree/main").startswith("Added m ")
    model = CATALOG["custom:someone/m-GGUF"]
    assert [name for name, _ in model.files] == ["m-Q4_K_M.gguf", "mmproj-F16.gguf"]
    app.choose(model.id, "whisper-base")
    settings = config.load_settings()
    assert (settings.local_model, settings.stt_model) == (model.id, "whisper-base")
    app.delete_model(model.id)
    assert model.id not in CATALOG


def test_only_real_models_are_added(monkeypatch):
    repository(monkeypatch, {"readme.md": 1})
    app = controller.Controller()
    assert "no supported model" in app.add_model("a/b")
    assert "owner/name" in app.add_model("nonsense")


def test_a_damaged_list_cannot_write_outside_the_models(data_dir):
    path = data_dir / "list.json"
    bad = {"repo": "a/b", "revision": "a" * 40, "kind": "llm", "files": [["../x", 1]]}
    path.write_text(json.dumps([bad, 7]))
    custom_models.load(path)
    assert "custom:a/b" not in CATALOG


def test_a_model_downloads_beside_the_running_ones(data_dir, monkeypatch):
    def fake(url, target, progress, sha256=None):
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text("x")
        progress(1)

    monkeypatch.setattr(controller, "download", fake)
    app = controller.Controller()
    app.fetch("whisper-base")
    for _ in range(100):
        if not app.poll()["fetch"]:
            break
        time.sleep(0.02)
    assert not CATALOG["whisper-base"].missing(data_dir)
    app.delete_model("whisper-base")
    assert CATALOG["whisper-base"].missing(data_dir)


def test_the_languages_follow_the_downloaded_speech_models(data_dir):
    def download(name):
        model = CATALOG[name]
        for file, _ in model.files:
            model.folder(data_dir).mkdir(parents=True, exist_ok=True)
            (model.folder(data_dir) / file).write_text("x")

    app = controller.Controller()
    download("persian-turbo")
    assert app.poll()["settings"]["languages"] == ["Persian"]
    app.choose("holo-3.1-4b", "persian-turbo", "German")
    assert config.load_settings().stt_model == "whisper-medium"  # one that understands it
    download("whisper-small")
    assert "Automatic" in app.poll()["settings"]["languages"]


def test_a_whisper_gguf_is_not_a_command_model(data_dir, monkeypatch):
    body = {"sha": "a" * 40, "gguf": {"architecture": "whisper"},
            "siblings": [{"rfilename": "whisper-Q4_K_M.gguf", "size": 5}]}
    reply = httpx.Response(200, json=body, request=httpx.Request("GET", "https://x"))
    monkeypatch.setattr(httpx, "get", lambda *a, **k: reply)
    assert "cannot run" in controller.Controller().add_model("a/whisper-gguf")
    path = data_dir / "list.json"
    old = {"repo": "a/b", "revision": "a" * 40, "kind": "llm",
           "files": [["whisper-Q4_K_M.gguf", 5]]}
    path.write_text(json.dumps([old]))
    custom_models.load(path)
    assert "custom:a/b" not in CATALOG
