import asyncio
import json
import re

from memo.commands import instant, library, routines
from memo.tools.notes import note_tools
from memo.tools.reminders import Reminders


def test_a_reminder_rings_once_when_its_time_comes(tmp_path, monkeypatch):
    reminders = Reminders(tmp_path / "r.json")
    now = [1000.0]
    monkeypatch.setattr("memo.tools.reminders.time.time", lambda: now[0])
    reminders.add(10, "tea")
    assert reminders.due() == []
    now[0] += 601
    assert reminders.due() == ["tea"] and reminders.due() == []


def test_spoken_reminders_and_notes_are_understood():
    found = instant.match("۲۰ دقیقه دیگه یادم بنداز که آب بخورم", "windows")
    assert found.args == {"action": "set", "minutes": 20, "text": "آب بخورم"}
    assert instant.match("تایمر ۵ دقیقه بذار", "windows").args["minutes"] == 5
    assert instant.match("یادداشت کن نان بخر", "windows").args == {"action": "add", "text": "نان بخر"}
    assert instant.match("اسکرین شات بگیر", "windows").tool == "save_screenshot"


def test_notes_are_kept(tmp_path):
    (note,) = note_tools(tmp_path / "notes.txt")
    asyncio.run(note.run({"action": "add", "text": "buy  bread"}))
    assert "buy bread" in asyncio.run(note.run({"action": "read"}))


def test_the_users_own_commands(tmp_path):
    path = tmp_path / "commands.json"
    routines.create(path)
    assert [tool for tool, _ in routines.steps(path, "حالت کار.")] == ["open", "open_app"]
    assert routines.steps(path, "something else") == []
    path.write_text(json.dumps({"broken": 1}))
    assert routines.steps(path, "حالت کار") == []


def test_the_panel_offers_commands_in_both_languages():
    entries = library.entries()
    assert all(entry["english"] and entry["persian"] and entry["title"] for entry in entries)
    blank = re.compile(r"[{}]")
    for name in ("Open Chrome", "Set the volume", "Set a timer", "Take a screenshot"):
        entry = next(entry for entry in entries if entry["title"] == name)
        for language in ("english", "persian"):
            assert instant.match(blank.sub("", entry[language]), "windows"), entry[language]
