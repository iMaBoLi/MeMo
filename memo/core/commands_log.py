"""What the user asked for, newest last, so it can be found and repeated."""

import json
from datetime import datetime
from pathlib import Path

from memo.core import atomic
from memo.core.audit import redact

KEPT = 500


class CommandLog:
    def __init__(self, path: Path) -> None:
        self._path = path

    def add(self, text: str) -> None:
        entry = {
            "time": datetime.now().astimezone().isoformat(timespec="seconds"),
            "text": redact(text),
        }
        lines = [*self._lines(), json.dumps(entry, ensure_ascii=False)][-KEPT:]
        self._path.parent.mkdir(parents=True, exist_ok=True)
        atomic.write_text(self._path, "\n".join(lines) + "\n")

    def latest(self, count: int = KEPT) -> list[dict[str, str]]:
        """Newest first; damaged lines are skipped."""
        found = []
        for line in reversed(self._lines()):
            try:
                entry = json.loads(line)
                found.append({"time": str(entry["time"]), "text": str(entry["text"])})
            except (ValueError, KeyError, TypeError):
                continue
        return found[:count]

    def clear(self) -> None:
        self._path.unlink(missing_ok=True)

    def _lines(self) -> list[str]:
        if not self._path.is_file():
            return []
        return self._path.read_text(encoding="utf-8").splitlines()
