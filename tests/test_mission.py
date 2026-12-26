from memo.controller import Controller
from memo.tools.base import Risk, Tool, obj


async def fine(args):
    return "ran"


def app_with_tool():
    app = Controller()
    app._tools = {
        "open_url": Tool("open_url", "", obj(["url"], url={"type": "string"}), Risk.LOW, fine)
    }
    return app


def test_a_mission_is_recorded_without_typed_text_and_can_be_replayed():
    app = app_with_tool()
    app._emit("mission", text="open it")
    step = {"reason": "why", "ms": 5, "result": "Opened.", "ok": True}
    app._emit("step", tool="open_url", args={"url": "https://a.b"}, **step)
    app._emit("step", tool="type_text", args={"text": "hunter2"}, **step)
    mission = app._hub.features["mission"]
    assert mission.current["steps"][0]["reason"] == "why"
    app._emit("reply", text="Done.")
    saved = mission.missions()[0]
    assert saved["status"] == "Done" and "hunter2" not in str(saved)
    rows = mission.step_items(saved, True)
    assert rows[0]["buttons"] and not rows[1]["buttons"]
    assert app.feature("mission", "repeat", {"id": saved["id"], "step": 0})["output"] == "ran"
    assert not app.feature("mission", "repeat", {"id": saved["id"], "step": 1})["ok"]
    assert app.feature("mission", "show", {"id": saved["id"]})["ok"]
    assert app.feature_page("mission")


def test_developer_mode_asks_approval_for_risky_tools_and_saves_a_report():
    app = app_with_tool()
    app._tools["power"] = Tool("power", "", obj(), Risk.HIGH, fine)
    assert not app.feature("developer", "try", {"tool": "power", "args": "{}"})["ok"]
    ok = app.feature("developer", "try", {"tool": "power", "args": "{}", "approve": True})
    assert ok["output"] == "ran"
    path = app.feature("developer", "report")["output"]
    assert "MeMo" in open(path, encoding="utf-8").read()
