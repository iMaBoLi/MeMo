import asyncio
import json
import os
import sys

import pytest

from memo.core.agent import Agent
from memo.core.audit import AuditLog
from memo.tools import all_tools, control, watch
from memo.tools.base import Risk, ToolError

MONITOR = {"left": 0, "top": 0, "width": 1920, "height": 1080}


def tool_call(name, args):
    function = {"name": name, "arguments": json.dumps(args)}
    return {"content": None, "tool_calls": [{"id": "1", "type": "function", "function": function}]}


def test_the_grid_covers_the_screen():
    assert control.pixel(0, 0, MONITOR) == (0, 0)
    assert control.pixel(1000, 1000, MONITOR) == (1919, 1079)


def test_the_screen_mode_still_asks_before_critical_steps(monkeypatch):
    monkeypatch.setattr(control, "active_window", lambda: "chrome\nnews")
    tools = control.ask_before(all_tools(), "screen")
    assert tools["click"].risk_for({"target": "Search"}) == Risk.LOW
    assert tools["click"].risk_for({"target": "Delete account"}) == Risk.HIGH
    assert tools["press_keys"].risk_for({"keys": ["shift", "delete"]}) == Risk.HIGH
    assert tools["type_text"].risk_for({"text": "hello"}) == Risk.LOW
    assert tools["run_command"].risk_for({"argv": ["x"]}) == Risk.HIGH


def test_typing_into_a_terminal_or_unknown_window_asks(monkeypatch):
    tools = control.ask_before(all_tools(), "screen")
    for window in ("powershell\nwindows", "explorer\nrun", ""):
        monkeypatch.setattr(control, "active_window", lambda window=window: window)
        assert tools["type_text"].risk_for({"text": "x"}) == Risk.HIGH


def test_asking_every_time_changes_nothing():
    tools = control.ask_before(all_tools(), "every")
    assert tools["click"].risk_for({"target": "Search"}) == Risk.MEDIUM
    assert tools["type_text"].risk_for({"text": "x"}) == Risk.HIGH


def test_the_model_sees_only_the_latest_picture(tmp_path):
    seen = []

    class Model:
        replies = [
            tool_call("look_at_screen", {}),
            tool_call("look_at_screen", {}),
            {"content": "ok"},
        ]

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
        sample=iter([bytes([n]) * 100 for n in (0, 0, 200, 200)]).__next__,
    )
    assert asyncio.run(agent.handle("look at it")) == "ok"
    assert seen == [0, 1, 1]


TWO = [MONITOR, {"left": -1280, "top": 0, "width": 1280, "height": 1024}]


@pytest.fixture(autouse=True)
def first_monitor():
    yield
    control.prefer(1)
    control.reset_monitor()


def test_the_chosen_monitor_is_used(monkeypatch):
    monkeypatch.setattr(control, "monitors", lambda: TWO)
    control.prefer(2)
    assert control.pixel(0, 0, control.current_monitor()) == (-1280, 0)
    control.prefer(7)  # unplugged since it was chosen
    assert control.current_monitor() == MONITOR
    assert control.screen_label() == " (monitor 1 of 2)"


def test_the_model_can_move_to_another_monitor_for_one_request(monkeypatch):
    monkeypatch.setattr(control, "monitors", lambda: TWO)
    tool = all_tools()["look_at_screen"]
    asyncio.run(tool.run({"monitor": 2}))
    assert control.current_monitor() == TWO[1]
    control.reset_monitor()
    assert control.current_monitor() == MONITOR
    with pytest.raises(ToolError):
        asyncio.run(tool.run({"monitor": 3}))


@pytest.mark.parametrize("pointer,stops", [((2, 3), True), ((-1278, 1), True),
                                           ((-600, 2), False), ((900, 500), False)])
def test_only_a_corner_stops(monkeypatch, pointer, stops):
    monkeypatch.setattr(control, "monitors", lambda: TWO)
    monkeypatch.setattr(control, "_pointer", lambda: pointer)
    if stops:
        with pytest.raises(control.Stopped):
            control.check_takeover()
    else:
        control.check_takeover()


def frames(*levels):
    """Samples of a screen of one grey level each; the last one stays."""
    left = [bytes([level]) * 100 for level in levels]
    return lambda: left.pop(0) if len(left) > 1 else left[0]


def test_small_noise_is_not_a_change():
    still = bytes(1000)
    assert not watch.changed(still, bytes([10]) * 1000)
    assert not watch.changed(still, bytes([255]) * 3 + bytes(997))  # a cursor
    assert watch.changed(still, bytes([255]) * 50 + bytes(950))


def test_waits_until_the_screen_stops_moving():
    seen = asyncio.run(watch.settled(frames(0, 80, 160, 250), interval=0.001))
    assert seen == bytes([250]) * 100


def test_watches_for_a_change(monkeypatch):
    monkeypatch.setattr(control, "check_takeover", lambda: None)
    assert asyncio.run(watch.until_changed(1, frames(0, 0, 200), interval=0.001))
    assert not asyncio.run(watch.until_changed(0.02, frames(0), interval=0.005))


def test_an_unchanged_screen_is_not_sent_again(tmp_path):
    sent = []

    class Model:
        replies = [
            tool_call("look_at_screen", {}),
            tool_call("look_at_screen", {}),
            {"content": "ok"},
        ]

        async def complete(self, messages, tools):
            sent.append(messages[-1]["content"])
            return self.replies.pop(0)

    async def yes(*args):
        return True

    captures = []
    agent = Agent(
        Model(), all_tools(), AuditLog(tmp_path / "log"), "computer", yes, yes,
        capture=lambda: captures.append(1) or "data:,", sample=frames(5),
    )
    asyncio.run(agent.handle("look"))
    assert len(captures) == 1 and sent[-1] == "The screen has not changed."


@pytest.mark.skipif(sys.platform == "win32", reason="xdotool is for Linux")
def test_an_old_xdotool_still_tells_the_program(monkeypatch):
    def old(*args):
        if args[0] == "getwindowclassname":
            raise control.subprocess.CalledProcessError(1, "xdotool")
        return {"getactivewindow": "7\n", "getwindowpid": f"{os.getpid()}\n",
                "getwindowname": "Notes\n"}[args[0]]

    monkeypatch.setattr(control, "_xdotool", old)
    monkeypatch.setattr(control, "current_os", lambda: "linux")
    monkeypatch.setattr(control.sys, "platform", "linux")
    program, title = control.active_window().split("\n")
    assert program and title == "notes"
