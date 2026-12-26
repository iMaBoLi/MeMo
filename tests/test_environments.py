import asyncio

import pytest

from memo.controller import Controller
from memo.features.profiles import task_of
from memo.settings import permissions
from memo.system import hotkeys, windows


@pytest.fixture
def app():
    app = Controller()
    app.sent = []
    app.command = app.sent.append
    return app


def test_wmctrl_and_fitting_windows():
    line = "0x01 0 42 10 20 800 600 gedit.Gedit host My notes - gedit"
    found = windows.parse_wmctrl(line + "\n0x02 -1 1 0 0 9 9 a.b h panel")
    assert [(w["program"], w["title"]) for w in found] == [("Gedit", "My notes - gedit")]
    screen = [{"left": 0, "top": 0, "width": 1000, "height": 700}]
    lost = {"x": 4000, "y": 0, "width": 2000, "height": 500}
    assert windows.fit(lost, screen) == (0, 0, 1000, 500)


def test_shortcuts_are_parsed():
    assert hotkeys.parse("Ctrl+Alt+K") == "<ctrl>+<alt>+k"
    assert hotkeys.parse("k") == "" and hotkeys.parse("ctrl+shift") == ""


def test_a_profile_applies_only_in_its_program(app):
    profiles = app._hub.features["profiles"]
    app.feature("profiles", "create", {"name": "Editor", "app": "gedit"})
    app.feature("profiles", "behaviour", {"instructions": "Answer shortly", "model": "m-1"})
    app.feature("profiles", "permission", {"group": "command", "level": "off"})
    app.feature("profiles", "phrase", {"say": "tidy", "run": "delete old files"})
    assert app._hub.context() == ""
    profiles.window = "gedit\nnotes"
    assert "Answer shortly" in app._hub.context()
    assert app._hub.tighten(permissions.load())["command"] == "off"
    assert app._hub.model_for("hello") == "m-1"
    name, args = app._hub.routine("Tidy")[0]
    tool = profiles.tools()[0]
    assert name == "run_shortcut" and tool.risk_for(args) == 2
    asyncio.run(tool.run(args))
    assert app._hub.features["workflows"].runner.run["steps"][0]["command"] == "delete old files"


def test_models_by_kind_of_task(app):
    assert task_of("این متن را ترجمه کن") == "translate"
    app.feature("profiles", "task_models", {"code": "coder-7b"})
    assert app._hub.model_for("fix this python bug") == "coder-7b"
    assert app._hub.model_for("hello") == ""


def test_focus_holds_distractions_and_runs_commands(app, monkeypatch):
    focus = app._hub.features["focus"]
    app.feature("focus", "setup", {"quiet": True, "start": "open editor", "end": "lock"})
    assert app.feature("focus", "begin", {"task": "write", "minutes": "1"})["ok"]
    assert app._hub.quiet() and app.sent == ["open editor"]
    focus.session["ends"] = 0
    focus.tick()
    assert not app._hub.quiet() and app.sent[-1] == "lock"
    assert focus.data().load()["done"][0][1] == "write"


def test_workspace_restores_without_closing(app, monkeypatch, tmp_path):
    program = tmp_path / "tool"
    program.write_text("")
    open_now = [{"id": 1, "program": "Code", "path": "/x", "title": "a", "x": 5, "y": 6,
                 "width": 300, "height": 200}]
    saved = open_now + [{**open_now[0], "program": "Term", "path": str(program)}]
    monkeypatch.setattr(windows, "listed", lambda: saved)
    monkeypatch.setattr(windows, "monitors", list)
    app.feature("workspaces", "save", {"name": "Dev", "kind": "Coding"})
    monkeypatch.setattr(windows, "listed", lambda: open_now)
    moved, started = [], []
    monkeypatch.setattr(windows, "move", lambda *args: moved.append(args))
    monkeypatch.setattr(windows, "start", started.append)
    assert app._hub.routine("workspace dev")[0][0] == "open_workspace"
    app._hub.features["workspaces"].restore("Dev")
    assert moved == [(1, 5, 6, 300, 200)] and started == [str(program)]


def test_sessions_remember_commands_and_files(app, tmp_path):
    app.feature("sessions", "create", {"name": "site", "goal": "ship it"})
    app.feature("sessions", "add_file", {"path": str(tmp_path)})
    app._emit("mission", text="build the page")
    session = app._hub.features["sessions"].data().load()["sessions"][0]
    assert session["files"] == [str(tmp_path)]
    assert session["history"][0][1] == "build the page"
    assert app.feature_page("sessions")
