import time

import httpx
import pytest

from memo import controller
from memo.ai import download, hardware
from memo.ai.models import CATALOG
from memo.core.audit import AuditLog
from memo.settings import config


@pytest.fixture(autouse=True)
def data_dir(tmp_path, monkeypatch):
    monkeypatch.setenv("MEMO_DATA_DIR", str(tmp_path))
    computer = hardware.Hardware(15.7, 12, "", 0)  # the same on every machine
    monkeypatch.setattr(hardware, "detect", lambda: computer)
    monkeypatch.setattr(hardware, "free_disk_gb", lambda folder: 100.0)
    for key in config.SAVED:
        monkeypatch.delenv(key, raising=False)
    return tmp_path


def test_first_run_lists_the_engine_and_both_models():
    state = controller.Controller().poll()
    assert state["phase"] == "setup"
    assert len(state["needs"]) == 3


def test_saved_settings_change_what_is_needed():
    config.save({"LOCAL_MODEL": "holo-3.1-9b", "MEMO_LANGUAGE": "English", "PATH": "no"})
    settings = config.load_settings()
    assert [model.id for model in controller.wanted_models(settings)] == [
        "holo-3.1-9b",
        "whisper-medium",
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
        headers: dict = {}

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


def test_the_model_list_marks_the_choice_and_a_suggestion():
    found = controller.Controller().models()
    assert {model["kind"] for model in found["models"]} == {"llm", "stt"}
    assert sum(model["recommended"] for model in found["models"]) == 2
    assert [m["id"] for m in found["models"] if m["selected"]] == ["holo-3.1-4b", "persian-turbo"]
    assert found["hardware"]["ram"] > 0


def test_choosing_a_model_saves_it_and_starts_the_download(monkeypatch):
    app = controller.Controller()
    started = []
    monkeypatch.setattr(app, "install", lambda: started.append(True))
    app.use("whisper-medium")
    assert config.load_settings().stt_model == "whisper-medium" and started
    app.use("nope")
    assert len(started) == 1


def test_preferences_are_validated_and_saved():
    app = controller.Controller()
    app.set_preference("THEME", "light")
    app.set_preference("THEME", "neon")
    app.set_preference("PATH", "x")
    assert app.poll()["prefs"]["THEME"] == "light"
    assert "PATH" not in config.read_saved()
    config.save({"LOCAL_MODEL": "holo-3.1-9b"})  # saving the models keeps the choices
    assert controller.Controller().poll()["prefs"]["THEME"] == "light"


def test_memory_and_history_can_be_managed(data_dir):
    app = controller.Controller()
    app.add_fact("  my   editor is notepad ")
    assert app.facts() == ["my editor is notepad"]
    app.delete_fact(1)
    assert app.facts() == []
    AuditLog(data_dir / "logs" / "audit.log").record("computer", "open_app", {"name": "a"}, "ok")
    AuditLog(data_dir / "logs" / "audit.log").record("computer", "power", {}, "denied")
    assert [entry["tool"] for entry in app.history()] == ["power", "open_app"]
    app.clear_history()
    assert app.history() == []


def test_files_of_an_earlier_version_move_next_to_the_program(tmp_path):
    old, base = tmp_path / "old", tmp_path / "new"
    (old / "models" / "m").mkdir(parents=True)
    (old / "settings.json").write_text("{}")
    config.migrate(old, base)
    assert (base / "config" / "settings.json").is_file() and (base / "models" / "m").is_dir()
    assert not (old / "models").exists()
