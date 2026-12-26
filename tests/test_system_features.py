import json
import shutil
import zipfile
from pathlib import Path

import pytest

from memo.controller import Controller
from memo.features import diagnostics, doctor, plugins, reports
from memo.features.base import FeatureError

EXAMPLE = Path(__file__).resolve().parent.parent / "examples" / "plugins" / "dice"


def test_the_example_plugin_runs_only_when_switched_on(tmp_path):
    feature = Controller()._hub.features["plugins"]
    archive = tmp_path / "dice.zip"
    with zipfile.ZipFile(archive, "w") as found:
        for path in EXAMPLE.iterdir():
            found.write(path, f"dice/{path.name}")
    feature.install(archive)
    with pytest.raises(FeatureError):
        feature.call("dice", "roll", {})
    feature.switch("dice", True)
    assert len(json.loads(feature.call("dice", "roll", {"count": 3}))) == 3
    feature.install(EXAMPLE)  # a new copy has to be approved again
    assert feature.installed()[0]["on"] is False


def test_a_plugin_gets_no_secrets_and_bad_ones_are_refused(tmp_path, monkeypatch):
    monkeypatch.setenv("LLM_API_KEY", "secret")
    (tmp_path / "main.py").write_text(
        "import os, json\nprint(json.dumps({'result': 'LLM_API_KEY' in os.environ}))")
    assert plugins.run(tmp_path, {}) == {"result": False}
    (tmp_path / "plugin.json").write_text('{"id": "../x", "version": "1", "api": 1}')
    with pytest.raises(FeatureError):
        plugins.manifest(tmp_path)


def test_backups_repair_only_what_is_damaged():
    app = Controller()
    feature = app._hub.features["diagnostics"]
    data = feature.hub.data_dir / "data"
    data.mkdir(parents=True, exist_ok=True)
    (data / "a.json").write_text("[1]")
    (data / "b.json").write_text("[2]")
    feature.save_backup()
    (data / "a.json").write_text("{broken")
    (data / "b.json").write_text("[3]")
    assert [p.name for p in diagnostics.damaged(feature.hub.data_dir)] == ["a.json"]
    assert app.feature("diagnostics", "repair")["ok"]
    assert (data / "a.json").read_text() == "[1]" and (data / "b.json").read_text() == "[3]"
    assert "MeMo" in feature.report() and str(Path.home()) not in feature.report()


def test_backup_members_cannot_climb_out(tmp_path):
    with zipfile.ZipFile(tmp_path / "x.zip", "w") as archive:
        archive.writestr("data/../../evil", "x")
        archive.writestr("other/x", "x")
        archive.writestr("data/ok.json", "1")
    with zipfile.ZipFile(tmp_path / "x.zip") as archive:
        assert diagnostics.members(archive) == ["data/ok.json"]


def test_common_errors_are_explained():
    found = doctor.diagnose("x\nOSError: [Errno 98] Address already in use\n")
    assert found[0][1] == "Another program uses that port."
    assert doctor.diagnose("all good") == []


def test_themes_are_checked_and_eased_under_pressure(tmp_path):
    app = Controller()
    assert app.poll()["look"] == {}
    app.feature("appearance", "theme", {"theme": "neon"})
    app.feature("appearance", "effects", {"blur": "999", "accent": "red;}", "scale": "150"})
    look = app.poll()["look"]
    assert (look["blur"], look["accent"], look["scale"]) == (40, "#f0abfc", 150)
    performance = app._hub.features["performance"]
    performance.sample(10, 95, 100)
    assert app.poll()["look"]["blur"] == 0
    performance.sample(10, 50, 100)
    assert app.poll()["look"]["blur"] == 40
    assert app.feature("appearance", "keys", {"listen": "ctrl+alt+m"})["ok"]
    assert "<ctrl>+<alt>+m" in app._hub.features["appearance"].hotkeys()
    assert app.feature("appearance", "keys", {"listen": "m"})["ok"] is False


def test_reports_are_written_in_three_formats(tmp_path):
    table = tmp_path / "t.csv"
    table.write_text("month,sales\nJan,3\nFeb,5\n")
    feature = Controller()._hub.features["reports"]
    feature.from_csv(table, "line")
    for kind, start in (("html", b"<!doc"), ("png", b"\x89PNG"), ("pdf", b"%PDF")):
        assert reports.export(feature.charts(), tmp_path, kind).read_bytes().startswith(start)
    feature.from_text("errors: 3\nwarnings = 1,200", "pie")
    assert feature.own[1] == [["errors", 3.0], ["warnings", 1200.0]] and shutil.which("python3")
