"""Finished tasks kept step by step, so that they can be played again exactly."""

import json
import uuid
from datetime import datetime
from pathlib import Path
from typing import Any

from memo.core import atomic

KEPT = 200  # the unnamed ones; a task given a name stays until it is deleted


class Recordings:
    def __init__(self, path: Path, keep: int = KEPT) -> None:
        self._path, self._keep = path, keep

    def all(self) -> list[dict[str, Any]]:
        """Newest first."""
        try:
            found = json.loads(self._path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return []
        return [one for one in found if isinstance(one, dict) and one.get("steps")]

    def get(self, key: str) -> dict[str, Any] | None:
        return next((one for one in self.all() if one.get("id") == key), None)

    def add(self, title: str, steps: list[dict[str, Any]], shown: bool = False) -> str:
        """shown: the user showed it by doing it."""
        entry = {
            "id": uuid.uuid4().hex,
            "time": datetime.now().astimezone().isoformat(timespec="seconds"),
            "title": title[:200],
            "named": False,
            "shown": shown,
            "steps": steps,
        }
        kept, unnamed = [], 0
        for one in [entry, *self.all()]:
            unnamed += not one.get("named")
            if one.get("named") or unnamed <= self._keep:
                kept.append(one)
        self._write(kept)
        return entry["id"]

    def rename(self, key: str, title: str) -> None:
        entries = self.all()
        for one in entries:
            if one.get("id") == key and title.strip():
                one["title"], one["named"] = title.strip()[:200], True
        self._write(entries)

    def edit_step(self, key: str, number: int, pause: float | None) -> None:
        """Change the wait before a step; pause None takes the step out (never the last one)."""
        entries = self.all()
        for one in entries:
            steps = one["steps"]
            if one.get("id") != key or not 0 <= number < len(steps):
                continue
            _as_pauses(steps)
            if pause is not None:
                steps[number]["pause"] = round(min(max(pause, 0.0), 3600.0), 3)
            elif len(steps) > 1:
                del steps[number]
        self._write(entries)

    def delete(self, key: str) -> None:
        self._write([one for one in self.all() if one.get("id") != key])

    def _write(self, entries: list[dict[str, Any]]) -> None:
        self._path.parent.mkdir(parents=True, exist_ok=True)
        atomic.write_text(self._path, json.dumps(entries, ensure_ascii=False))


def _as_pauses(steps: list[dict[str, Any]]) -> None:
    """Older recordings keep only the time of each step: an edit needs the waits."""
    last = 0.0
    for step in steps:
        at = step.pop("at", None)
        if at is not None:
            step.setdefault("pause", round(max(0.0, at - last), 3))
            last = at
