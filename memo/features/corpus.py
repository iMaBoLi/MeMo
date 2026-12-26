"""What MeMo already keeps about the user's work, gathered as dated records.

Read-only: the graph and the timeline are built from this each time, so new notes and
documents appear by themselves and nothing is copied anywhere.
"""

import json
import re
import sqlite3
from contextlib import closing
from datetime import datetime
from typing import NamedTuple

from memo.tools.memory import Memory

_NOTE = re.compile(r"^(\d{4}-\d\d-\d\d \d\d:\d\d)\s+(.+)$")
MAX_PARTS = 3000


class Record(NamedTuple):
    time: str  # ISO, "" when unknown
    kind: str
    source: str
    text: str
    project: str = ""


def notes(hub) -> list[Record]:
    path = hub.data_dir / "data" / "notes.txt"
    if not path.is_file():
        return []
    found = []
    for line in path.read_text("utf-8", errors="replace").splitlines():
        if match := _NOTE.match(line):
            found.append(Record(match[1].replace(" ", "T"), "Note", "Notes", match[2]))
    return found


def memory(hub) -> list[Record]:
    try:
        facts = Memory(hub.data_dir / "data" / "memory.json").facts()
    except (OSError, ValueError):
        return []
    return [Record("", "Memory", "Memory", fact) for fact in facts]


def documents(hub) -> list[Record]:
    """The passages of the documents the user added to the knowledge base."""
    path = hub.data_dir / "data" / "knowledge.db"
    if not path.is_file():
        return []
    try:
        with closing(sqlite3.connect(f"{path.as_uri()}?mode=ro", uri=True, timeout=10)) as db:
            rows = db.execute(
                "SELECT parts.path, parts.content, docs.mtime FROM parts "
                "JOIN docs ON docs.path = parts.path LIMIT ?", (MAX_PARTS,)).fetchall()
    except sqlite3.Error:
        return []
    return [Record(datetime.fromtimestamp(mtime).isoformat(timespec="minutes"), "Document",
                   name, content) for name, content, mtime in rows]


def projects(hub) -> list[Record]:
    found = []
    for project in hub.features["projects"]._data().load():
        for step in project["steps"]:
            found.append(Record(step["due"], "Project", project["name"],
                                f"{step['title']} — {step['percent']}%", project["name"]))
    return found


def tasks(hub) -> list[Record]:
    try:
        return [Record(t["due"], "Task", "Tasks", t["title"]) for t in hub.controller.tasks()]
    except (OSError, ValueError, KeyError, json.JSONDecodeError):
        return []


def commands(hub) -> list[Record]:
    return [Record(c["time"][:16], "Command", "Commands", c["text"])
            for c in hub.controller.command_history()]
