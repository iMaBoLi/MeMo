import json

import pytest

from memo import controller
from memo.ai import hardware
from memo.core.commands_log import KEPT, CommandLog
from memo.settings import config, preferences
from memo.system.resources import Meter


@pytest.fixture(autouse=True)
def data_dir(tmp_path, monkeypatch):
    monkeypatch.setenv("MEMO_DATA_DIR", str(tmp_path))
    computer = hardware.Hardware(15.7, 12, "", 0)
    monkeypatch.setattr(hardware, "detect", lambda: computer)
    monkeypatch.setattr(hardware, "free_disk_gb", lambda folder: 100.0)
    for key in config.SAVED:
        monkeypatch.delenv(key, raising=False)
    return tmp_path


def test_resources_are_measured_on_this_system(tmp_path):
    meter = Meter()
    meter.read(tmp_path)
    sum(range(3_000_000))  # some work, so processor time passes
    found = meter.read(tmp_path / "not-made-yet")
    assert 0 < found["memory_used"] < found["memory_total"]
    assert found["disk_free"] > 0
    assert found["cpu"] is None or 0 <= found["cpu"] <= 100


def test_command_log_keeps_the_newest_without_secrets(tmp_path):
    log = CommandLog(tmp_path / "commands.log")
    for number in range(KEPT + 5):
        log.add(f"command {number}")
    log.add("login with password=hunter2")
    latest = log.latest()
    assert len(latest) == KEPT
    assert "hunter2" not in json.dumps(latest)
    assert latest[1]["text"] == f"command {KEPT + 4}"
    log.clear()
    assert log.latest() == []


def test_transcripts_are_remembered_and_cleared_with_the_history():
    app = controller.Controller()
    app._emit("transcript", text="باز کن کروم")
    assert app.command_history()[0]["text"] == "باز کن کروم"
    app.clear_history()
    assert app.command_history() == []


def test_dashboard_names_the_models_in_use():
    found = controller.Controller().dashboard()
    assert found["local"] and found["model"].startswith("Qwen")
    assert found["recent"] == []


def test_new_appearance_choices_are_validated():
    assert preferences.valid("GLASS", "high")
    assert preferences.valid("ANIMATIONS", "reduced")
    assert not preferences.valid("UI_LANGUAGE", "xx")
