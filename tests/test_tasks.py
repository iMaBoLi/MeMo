import asyncio
from datetime import date, datetime

import pytest

from memo.controller import Controller
from memo.core.schedules import ScheduleProblem, Schedules
from memo.tools.base import ToolError
from memo.tools.tasks import Tasks


def test_tasks_are_ordered_finished_and_reminded_once_a_day(tmp_path):
    tasks = Tasks(tmp_path / "tasks.json")
    tasks.add("later", "low")
    tasks.add("پرداخت قبض", "high", "2026-01-01")
    assert [task["title"] for task in tasks.all()] == ["پرداخت قبض", "later"]
    assert tasks.to_remind(date(2026, 1, 2)) == ["پرداخت قبض"]
    assert tasks.to_remind(date(2026, 1, 2)) == []
    assert tasks.to_remind(date(2026, 1, 3)) == ["پرداخت قبض"]
    tools = {tool.name: tool for tool in tasks.tools()}
    assert "overdue" in asyncio.run(tools["list_tasks"].run({}))
    asyncio.run(tools["finish_task"].run({"number": 1}))
    assert tasks.to_remind(date(2027, 1, 1)) == []
    with pytest.raises(ToolError):
        tasks.add("x", due="tomorrow")


def test_schedules_run_when_due_and_only_once_after_a_long_pause(tmp_path):
    schedules = Schedules(tmp_path / "schedules.json")
    start = datetime(2026, 3, 1, 7, 0)
    schedules.add("open chrome", "daily", "08:00", start)
    schedules.add("mute", "every", "30", start)
    assert schedules.due(datetime(2026, 3, 1, 7, 10)) == []
    assert schedules.due(datetime(2026, 3, 1, 8, 0)) == ["open chrome", "mute"]
    assert schedules.due(datetime(2026, 3, 5, 9, 0)) == ["open chrome", "mute"]
    assert schedules.due(datetime(2026, 3, 5, 9, 1)) == []
    schedules.change(schedules.all()[0]["id"], False)
    assert schedules.due(datetime(2030, 1, 1)) == ["mute"]
    for bad in (("", "daily", "08:00"), ("a", "daily", "25:00"), ("a", "every", "1")):
        with pytest.raises(ScheduleProblem):
            schedules.add(*bad)


def test_the_controller_runs_what_is_due(monkeypatch):
    app = Controller()
    assert app.add_task("today", "normal", date.today().isoformat()) == ""
    assert app.add_schedule("mute", "every", "5") == ""
    ran = []
    monkeypatch.setattr(app, "command", ran.append)
    monkeypatch.setattr(Schedules, "due", lambda self: ["mute"])
    monkeypatch.setattr("memo.controller.chime", lambda: None)
    app._tick()
    assert ran == ["mute"]
    assert {"kind": "reminder", "text": "today"} in app.poll()["events"]
