"""Copies of what a file looked like before MeMo changed it, so the change can be taken back.

Kept in MeMo's own data folder, which the file tools cannot read or change.
"""

import hashlib
import json
import os
import threading
import uuid
from datetime import datetime
from pathlib import Path

KEPT = 30
MAX_BYTES = 10_000_000  # larger files are changed without a copy
_lock = threading.Lock()  # tools run on one thread, the window calls from another


class UndoProblem(Exception):
    """A failure whose message is safe to show to the user."""


def digest(path: Path) -> str:
    found = hashlib.sha256()
    with path.open("rb") as file:
        while block := file.read(65536):
            found.update(block)
    return found.hexdigest()


def snapshot(path: Path) -> bytes | None:
    """The file's content now; None when there is no file or it is too large to keep."""
    try:
        if not path.is_file() or path.is_symlink() or path.stat().st_size > MAX_BYTES:
            return None
        return path.read_bytes()
    except OSError:
        return None


class Journal:
    def __init__(self, folder: Path) -> None:
        self._folder = folder

    def entries(self) -> list[dict[str, str]]:
        """Newest first."""
        try:
            found = json.loads((self._folder / "journal.json").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return []
        return found if isinstance(found, list) else []

    def record(self, kind: str, path: Path, before: bytes | None = None) -> None:
        """kind: "created", "replaced" or "trashed". Call after the change."""
        if kind != "created" and before is None:
            return  # nothing was kept, so there is nothing to offer
        with _lock:
            self._folder.mkdir(parents=True, exist_ok=True)
            entry = {
                "id": uuid.uuid4().hex,
                "time": datetime.now().astimezone().isoformat(timespec="seconds"),
                "kind": kind,
                "path": str(path),
                "after": "" if kind == "trashed" else digest(path),
            }
            if before is not None:
                copy = self._folder / f"{entry['id']}.bak"
                copy.touch(mode=0o600)
                copy.write_bytes(before)
            self._save([entry, *self.entries()])

    def undo(self, change: str, allowed) -> str:
        """Take back one change. `allowed` checks the path as the file tools do."""
        with _lock:
            entries = self.entries()
            entry = next((one for one in entries if one["id"] == change), None)
            if not entry:
                raise UndoProblem("That change can no longer be undone.")
            path = allowed(entry["path"])
            if entry["kind"] == "trashed":
                if path.exists():
                    raise UndoProblem("Something with that name exists again, so nothing was done. "
                              "Rename it and try again.")
            elif not path.is_file() or digest(path) != entry["after"]:
                raise UndoProblem("The file was changed since then, so nothing was done.")
            copy = self._folder / f"{entry['id']}.bak"
            try:
                if entry["kind"] == "created":
                    path.unlink()  # exactly what MeMo wrote, so nothing of the user's is lost
                else:
                    path.parent.mkdir(parents=True, exist_ok=True)
                    path.write_bytes(copy.read_bytes())
            except OSError as error:
                raise UndoProblem(f"Could not undo it. Close the file and try again. ({error.strerror})") from error
            self._save([one for one in entries if one["id"] != change])
            copy.unlink(missing_ok=True)
        return f"Restored {path.name}." if entry["kind"] != "created" else f"Removed {path.name}."

    def _save(self, entries: list[dict[str, str]]) -> None:
        for old in entries[KEPT:]:
            (self._folder / f"{old['id']}.bak").unlink(missing_ok=True)
        target = self._folder / "journal.json"
        temporary = self._folder / "journal.tmp"
        temporary.write_text(json.dumps(entries[:KEPT], ensure_ascii=False), encoding="utf-8")
        os.replace(temporary, target)
