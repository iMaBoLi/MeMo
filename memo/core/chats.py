"""The saved conversations: what each one showed, and what the model remembers of it."""

import json
import threading
import uuid
from datetime import datetime
from pathlib import Path
from typing import Any

from memo.core import atomic
from memo.core.audit import redact

KEPT_CHATS = 100  # the unnamed ones; a chat given a name stays until it is deleted
KEPT_MESSAGES = 400
TITLE_LENGTH = 60


def _now() -> str:
    return datetime.now().astimezone().isoformat(timespec="milliseconds")


class Chats:
    """Safe to call from any thread. A new chat is listed once something is said in it."""

    def __init__(self, path: Path) -> None:
        self._path = path
        self._lock = threading.RLock()
        self._progress: dict[str, Any] | None = None  # the message about the running command
        self._steps = 0
        try:
            saved = json.loads(path.read_text(encoding="utf-8"))
            self._chats = [c for c in saved["chats"] if isinstance(c, dict) and c.get("messages")]
            self._current = str(saved["current"])
        except (OSError, ValueError, KeyError, TypeError):
            self._chats, self._current = [], uuid.uuid4().hex

    @property
    def current(self) -> str:
        return self._current

    def listing(self) -> list[dict[str, Any]]:
        """The latest first."""
        with self._lock:
            return [
                {"id": c["id"], "title": c["title"], "time": c["time"], "count": len(c["messages"])}
                for c in sorted(self._chats, key=lambda c: c["time"], reverse=True)
            ]

    def messages(self) -> list[dict[str, Any]]:
        with self._lock:
            chat = self._find(self._current)
            return [dict(message) for message in chat["messages"]] if chat else []

    def turns(self) -> list[list[dict[str, Any]]]:
        with self._lock:
            chat = self._find(self._current)
            return list(chat.get("turns") or []) if chat else []

    def new(self) -> None:
        with self._lock:
            if self._find(self._current):  # an empty chat is new already
                self._current, self._progress = uuid.uuid4().hex, None
                self._write()

    def open(self, key: str) -> bool:
        with self._lock:
            if not self._find(key):
                return False
            self._current, self._progress = key, None
            self._write()
            return True

    def rename(self, key: str, title: str) -> None:
        with self._lock:
            chat = self._find(key)
            if chat and title.strip():
                chat["title"], chat["named"] = title.strip()[:TITLE_LENGTH], True
                self._write()

    def delete(self, key: str) -> None:
        with self._lock:
            self._chats = [c for c in self._chats if c["id"] != key]
            if key == self._current:
                self._current, self._progress = uuid.uuid4().hex, None
            self._write()

    def keep_turns(self, turns: list[list[dict[str, Any]]]) -> None:
        with self._lock:
            if chat := self._find(self._current):
                chat["turns"] = redact(turns)
                self._write()

    def observe(self, kind: str, data: dict[str, Any]) -> None:
        """Write down what the window shows for this event, if it shows anything."""
        with self._lock:
            text = str(data.get("text", ""))
            if kind == "transcript":
                self._add({"kind": "you", "text": text})
            elif kind in ("busy", "idle"):
                self._progress = None
            elif kind == "rewritten":
                self._working()["rewritten"] = redact(text)
            elif kind == "action":
                working = self._working()
                self._steps += 1
                args = redact(data.get("args") or {})
                detail = " ".join(
                    " ".join(map(str, v)) if isinstance(v, list) else str(v) for v in args.values()
                )
                name = str(data.get("tool", "")).replace("_", " ")
                working["step"] = f"{self._steps}. {name} {detail[:80]}"
                working["steps"] = [*working.get("steps", []), working["step"]][-50:]
            elif kind == "recorded" and self._progress:
                self._progress["replay"] = data.get("id")
            elif kind in ("reply", "done"):
                self._finish("finished")
                self._add({"kind": "reply", "text": text})
            elif kind == "error":
                self._finish("failed")
                self._add({"kind": "error", "text": text})
            elif kind == "stopped":
                self._finish("failed")
                self._add({"kind": "stopped", "text": "Stopped."})
            elif kind == "reminder":
                self._add({"kind": "reminder", "text": f"Reminder: {text}"})
            elif kind == "expired":
                self._add({"kind": "error",
                           "text": "The question timed out, so nothing was done. Ask again."})
            else:
                return
            self._write()

    def _find(self, key: str) -> dict[str, Any] | None:
        return next((c for c in self._chats if c["id"] == key), None)

    def _working(self) -> dict[str, Any]:
        if self._progress is None:
            self._progress, self._steps = self._add({"kind": "action", "state": ""}), 0
        return self._progress

    def _finish(self, state: str) -> None:
        if self._progress:
            self._progress["state"] = state
        self._progress = None

    def _add(self, message: dict[str, Any]) -> dict[str, Any]:
        chat = self._find(self._current)
        if not chat:
            chat = {"id": self._current, "title": "New chat", "named": False,
                    "time": _now(), "messages": [], "turns": []}
            self._chats.append(chat)
            self._drop_oldest()
        if "text" in message:
            message["text"] = redact(message["text"])
        first = message["kind"] == "you" and not any(m["kind"] == "you" for m in chat["messages"])
        if first and not chat["named"]:
            chat["title"] = " ".join(message["text"].split())[:TITLE_LENGTH] or chat["title"]
        chat["time"] = message["time"] = _now()
        chat["messages"] = [*chat["messages"], message][-KEPT_MESSAGES:]
        return message

    def _drop_oldest(self) -> None:
        unnamed = sorted((c for c in self._chats if not c["named"]), key=lambda c: c["time"])
        gone = {c["id"] for c in unnamed[:-KEPT_CHATS]}
        self._chats = [c for c in self._chats if c["id"] not in gone]

    def _write(self) -> None:
        self._path.parent.mkdir(parents=True, exist_ok=True)
        saved = {"current": self._current, "chats": self._chats}
        atomic.write_text(self._path, json.dumps(saved, ensure_ascii=False))
