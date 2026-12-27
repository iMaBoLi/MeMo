"""Timers and reminders, kept in a file so they survive a restart."""

import json
import threading
import time
from datetime import datetime
from pathlib import Path

from memo.core import atomic
from memo.tools.base import Args, Risk, Tool, ToolError, obj

MAX_REMINDERS = 50
MAX_MINUTES = 7 * 24 * 60


class Reminders:
    def __init__(self, path: Path) -> None:
        self._path = path
        self._lock = threading.Lock()  # read by the timer thread, written by tools

    def waiting(self) -> list[dict]:
        if not self._path.is_file():
            return []
        return json.loads(self._path.read_text(encoding="utf-8"))

    def _save(self, items: list[dict]) -> None:
        self._path.parent.mkdir(parents=True, exist_ok=True)
        atomic.write_text(self._path, json.dumps(items, ensure_ascii=False, indent=2))

    def add(self, minutes: int, text: str) -> None:
        with self._lock:
            items = self.waiting()
            if len(items) >= MAX_REMINDERS:
                raise ToolError("There are too many reminders. Cancel one first.")
            items.append({"at": time.time() + minutes * 60, "text": " ".join(text.split())[:300]})
            self._save(sorted(items, key=lambda item: item["at"]))

    def cancel(self, number: int) -> str:
        with self._lock:
            items = self.waiting()
            if not 1 <= number <= len(items):
                raise ToolError("There is no reminder with that number.")
            removed = items.pop(number - 1)
            self._save(items)
            return removed["text"]

    def due(self) -> list[str]:
        """Remove and return the reminders whose time has come."""
        with self._lock:
            items = self.waiting()
            now = time.time()
            ready = [item["text"] for item in items if item["at"] <= now]
            if ready:
                self._save([item for item in items if item["at"] > now])
            return ready

    def tools(self) -> list[Tool]:
        async def set_reminder(args: Args) -> str:
            self.add(args["minutes"], args["text"])
            return f"I will remind you in {args['minutes']} minutes."

        async def list_reminders(args: Args) -> str:
            lines = [
                f"{n}. {datetime.fromtimestamp(item['at']):%Y-%m-%d %H:%M} {item['text']}"
                for n, item in enumerate(self.waiting(), 1)
            ]
            return "\n".join(lines) or "There are no reminders."

        async def cancel_reminder(args: Args) -> str:
            return f"Cancelled: {self.cancel(args['number'])}"

        async def reminder(args: Args) -> str:
            action = args["action"]
            if action == "list":
                return await list_reminders(args)
            if action == "cancel":
                if "number" not in args:
                    raise ToolError("Give the number of the reminder.")
                return await cancel_reminder(args)
            if "minutes" not in args:
                raise ToolError("Give the minutes from now.")
            return await set_reminder({"text": "", **args})

        return [
            Tool(
                "reminder",
                "Set a timer or reminder that goes off after some minutes, list the waiting "
                "ones, or cancel one by its number.",
                obj(
                    ["action"],
                    action={"type": "string", "enum": ["set", "list", "cancel"]},
                    minutes={"type": "integer", "minimum": 1, "maximum": MAX_MINUTES},
                    text={"type": "string"},
                    number={"type": "integer", "minimum": 1},
                ),
                Risk.LOW,
                reminder,
            ),
        ]
