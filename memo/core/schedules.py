"""Commands that run by themselves: every day at a time, or every so many minutes.

A scheduled command goes the same way as a typed one, so permissions and
confirmations apply to it too.
"""

import json
import re
import threading
import uuid
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

from memo.core import atomic

MAX_SCHEDULES = 30
MIN_MINUTES, MAX_MINUTES = 5, 24 * 60
_TIME = re.compile(r"([01]\d|2[0-3]):[0-5]\d")
_lock = threading.Lock()


class ScheduleProblem(Exception):
    """A failure whose message is safe to show to the user."""


def next_run(kind: str, value: str, now: datetime) -> datetime:
    if kind == "every":
        return now + timedelta(minutes=int(value))
    hour, minute = map(int, value.split(":"))
    at = now.replace(hour=hour, minute=minute, second=0, microsecond=0)
    return at if at > now else at + timedelta(days=1)


class Schedules:
    def __init__(self, path: Path) -> None:
        self._path = path

    def all(self) -> list[dict[str, Any]]:
        try:
            found = json.loads(self._path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return []
        return found if isinstance(found, list) else []

    def _save(self, items: list[dict[str, Any]]) -> None:
        self._path.parent.mkdir(parents=True, exist_ok=True)
        atomic.write_text(self._path, json.dumps(items, ensure_ascii=False, indent=2))

    def add(self, command: str, kind: str, value: str, now: datetime | None = None) -> None:
        command, value = " ".join(command.split())[:500], value.strip()
        if not command:
            raise ScheduleProblem("Write the command to run.")
        if kind == "daily" and not _TIME.fullmatch(value):
            raise ScheduleProblem("Write the time as HH:MM, for example 08:30.")
        if kind == "every" and not (
            value.isdecimal() and MIN_MINUTES <= int(value) <= MAX_MINUTES
        ):
            raise ScheduleProblem("Choose between 5 and 1440 minutes.")
        if kind not in ("daily", "every"):
            raise ScheduleProblem("Unknown kind of schedule. Choose daily or every.")
        item = {"id": uuid.uuid4().hex, "command": command, "kind": kind, "value": value}
        item["enabled"] = True
        item["next"] = next_run(kind, value, now or datetime.now()).isoformat(timespec="seconds")
        with _lock:
            items = self.all()
            if len(items) >= MAX_SCHEDULES:
                raise ScheduleProblem("There are too many scheduled commands. Delete one first.")
            self._save([*items, item])

    def change(self, item_id: str, enabled: bool | None = None) -> None:
        """Switch one on or off; with enabled=None, delete it."""
        with _lock:
            items = self.all()
            item = next((one for one in items if one["id"] == item_id), None)
            if not item:
                return
            if enabled is None:
                items.remove(item)
            else:
                item["enabled"] = enabled
                after = next_run(item["kind"], item["value"], datetime.now())
                item["next"] = after.isoformat(timespec="seconds")
            self._save(items)

    def due(self, now: datetime | None = None) -> list[str]:
        """Commands to run now. Runs missed while MeMo was closed happen once, not many."""
        now = now or datetime.now()
        with _lock:
            items = self.all()
            ready = []
            for item in items:
                if item["enabled"] and datetime.fromisoformat(item["next"]) <= now:
                    ready.append(item["command"])
                    after = next_run(item["kind"], item["value"], now)
                    item["next"] = after.isoformat(timespec="seconds")
            if ready:
                self._save(items)
            return ready
