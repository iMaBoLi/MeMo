from types import SimpleNamespace

import pytest

from memo.controller import Controller
from memo.features.base import FeatureError
from memo.features.flows import holds, match
from memo.features.templates import without_personal
from memo.settings import permissions


@pytest.fixture
def app():
    app = Controller()
    app.sent = []
    app.command = app.sent.append
    app._assistant = SimpleNamespace(idle=True, queued=list, resumable=False)
    return app


def answer(app, text, ok=True):
    app._emit("mission", text=text)
    if not ok:
        app._emit("step", tool="x", args={}, ok=False, ms=1, result="", reason="")
    app._emit("reply", text="done")


def test_phrases_take_variables():
    assert match("open project {name}", "Open Project memo!") == {"name": "memo"}
    assert match("پروژه {name} را باز کن", "پروژه وبسایت را باز کن") == {"name": "وبسایت"}
    assert match("open project {name}", "close project memo") is None


def test_conditions():
    from datetime import datetime

    night = datetime(2026, 1, 1, 23, 0)
    assert holds({"when": "time", "right": "22:00-6:00"}, {}, True, "", night)
    assert holds({"when": "equals", "left": "{a}", "right": "1"}, {"a": "1"}, True, "", night)
    assert not holds({"when": "failed"}, {}, True, "", night)


def test_steps_run_one_after_another_with_conditions(app):
    flows = app._hub.features["workflows"]
    assert app.feature("workflows", "create", {"name": "w", "steps": "one"})["ok"]
    for command, when in (("if broken", "failed"), ("if fine", "ok")):
        app.feature("workflows", "step", {"command": command, "when": when})
    app.feature("workflows", "start", {"id": flows.data().load()[0]["id"]})
    flows.tick()
    assert app.sent == ["one"]
    app._emit("reply", text="of an earlier command")
    flows.tick()
    assert app.sent == ["one"]
    answer(app, "one", ok=False)
    flows.tick()
    assert app.sent == ["one", "if broken"]
    answer(app, "if broken")
    flows.tick()
    assert app.sent[-1] == "if fine" and flows.runner.run
    answer(app, "if fine")
    flows.tick()
    assert flows.runner.run is None


def test_own_phrase_becomes_a_tool_call_and_sensitive_ones_ask(app):
    flows = app._hub.features["workflows"]
    flows.add("clean", "clean {folder}", ["delete the old files in {folder}"])
    flows.add("hello", "say hello", ["what time is it"])
    tool = flows.tools()[0]
    name, args = app._hub.routine("clean downloads")[0]
    assert name == "run_workflow" and args["steps"] == ["delete the old files in downloads"]
    assert tool.risk_for(tool.validate(args)) == 2
    assert tool.risk_for(app._hub.routine("say hello")[0][1]) == 0


def test_a_template_only_gets_its_permissions_and_is_shared_clean(app):
    feature = app._hub.features["templates"]
    app.feature("templates", "choose", {"id": "builtin-Draft a post"})
    assert app.feature("templates", "use", {"v_topic": "cats"})["ok"]
    levels = app._hub.tighten(permissions.load())
    assert levels["command"] == "off" and levels["clipboard"] == "normal"
    with pytest.raises(FeatureError):
        app._hub.features["workflows"].runner.start("x", [], {})
    shared = without_personal("mail ali@x.ir in /home/ali/docs, token=abcdef123456")
    assert "ali" not in shared and "abcdef" not in shared
    path = app.feature("templates", "export", {"id": "builtin-Start the day"})["output"]
    assert app.feature("templates", "import_file", {"path": path})["ok"]
    assert len(feature.data().load()) == 1


def test_rules_fire_on_change_and_at_most_once_a_minute(app, tmp_path):
    rules = app._hub.features["rules"]
    args = {"event": "file", "value": str(tmp_path), "command": "look"}
    assert app.feature("rules", "create", args)["ok"]
    rules.tick()
    (tmp_path / "new.txt").write_text("x")
    rules._next = 0
    rules.tick()
    (tmp_path / "newer.txt").write_text("x")
    rules._next = 0
    rules.tick()
    assert app.sent == ["look"] and len(rules.data().load()["log"]) == 1
