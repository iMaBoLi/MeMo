import asyncio
import json

from memo.core.agent import Agent
from memo.core.audit import AuditLog
from memo.tools import all_tools, control
from memo.tools.base import Risk

MONITOR = {"left": 0, "top": 0, "width": 1920, "height": 1080}


def tool_call(name, args):
    function = {"name": name, "arguments": json.dumps(args)}
    return {"content": None, "tool_calls": [{"id": "1", "type": "function", "function": function}]}


def test_the_grid_covers_the_screen():
    assert control.pixel(0, 0, MONITOR) == (0, 0)
    assert control.pixel(1000, 1000, MONITOR) == (1919, 1079)


def test_autopilot_still_asks_before_critical_steps(monkeypatch):
    monkeypatch.setattr(control, "active_window", lambda: "chrome\nnews")
    tools = control.hands_free(all_tools(), True)
    assert tools["click"].risk_for({"target": "Search"}) == Risk.LOW
    assert tools["click"].risk_for({"target": "Delete account"}) == Risk.HIGH
    assert tools["press_keys"].risk_for({"keys": ["shift", "delete"]}) == Risk.HIGH
    assert tools["type_text"].risk_for({"text": "hello"}) == Risk.LOW
    assert tools["run_command"].risk_for({"program": "x", "args": []}) == Risk.HIGH


def test_typing_into_a_terminal_or_unknown_window_asks(monkeypatch):
    tools = control.hands_free(all_tools(), True)
    for window in ("powershell\nwindows", "explorer\nrun", ""):
        monkeypatch.setattr(control, "active_window", lambda window=window: window)
        assert tools["type_text"].risk_for({"text": "x"}) == Risk.HIGH


def test_without_autopilot_nothing_changes():
    tools = control.hands_free(all_tools(), False)
    assert tools["click"].risk_for({"target": "Search"}) == Risk.MEDIUM
    assert tools["type_text"].risk_for({"text": "x"}) == Risk.HIGH


def test_the_model_sees_only_the_latest_picture(tmp_path):
    seen = []

    class Model:
        replies = [tool_call("look_at_screen", {}), tool_call("look_at_screen", {}), {"content": "ok"}]

        async def complete(self, messages, tools):
            seen.append(sum(isinstance(m.get("content"), list) for m in messages))
            return self.replies.pop(0)

    async def yes(*args):
        return True

    async def quiet(*args):
        pass

    agent = Agent(
        Model(), all_tools(), AuditLog(tmp_path / "log"), "computer", yes, quiet,
        capture=lambda: "data:image/jpeg;base64,",
    )
    assert asyncio.run(agent.handle("look at it")) == "ok"
    assert seen == [0, 1, 1]
