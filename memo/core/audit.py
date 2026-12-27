"""Append-only log of executed actions, with obvious secrets removed."""

import json
import re
from datetime import datetime
from pathlib import Path
from typing import Any

_SECRET = re.compile(
    r"(?i)((?:password|passwd|token|secret|api[_-]?key|authorization)[\"']?\s*[=: ]\s*(?:bearer )?)"
    r"[^\s\"',]+|\b(?:sk|ghp|github_pat|gsk)[-_][\w-]{8,}"
)


_SECRET_FLAG = re.compile(r"(?i)--?[\w-]*(?:password|passwd|token|secret|api[_-]?key)")


def redact(value: Any) -> Any:
    """Mask secrets in a string, or in every string of a list or object."""
    if isinstance(value, dict):
        return {key: redact(item) for key, item in value.items()}
    if isinstance(value, list):
        # In argument lists the secret is often the item after its flag.
        return [
            "***" if i and _SECRET_FLAG.fullmatch(str(value[i - 1])) else redact(item)
            for i, item in enumerate(value)
        ]
    if isinstance(value, str):
        return _SECRET.sub(lambda m: (m.group(1) or "") + "***", value)
    return value


def keep_small(path: Path, limit: int = 5_000_000) -> None:
    """A log never grows without end: the full one becomes the single older copy."""
    try:
        if path.stat().st_size > limit:
            path.replace(path.with_name(path.name + ".1"))
    except OSError:
        pass  # not there yet, or open elsewhere: tried again next time


class AuditLog:
    def __init__(self, path: Path) -> None:
        self._path = path

    def record(self, device: str, tool: str, args: dict[str, Any], outcome: str) -> None:
        self._path.parent.mkdir(parents=True, exist_ok=True)
        entry = {
            "time": datetime.now().astimezone().isoformat(timespec="seconds"),
            "device": device,
            "tool": tool,
            "args": redact(args),
            "outcome": outcome,
        }
        keep_small(self._path)
        with self._path.open("a", encoding="utf-8") as file:
            file.write(json.dumps(entry, ensure_ascii=False) + "\n")
