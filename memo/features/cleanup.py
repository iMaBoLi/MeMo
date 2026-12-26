"""System cleanup: temporary files, caches, large and forgotten files.

Only the user's own files in known places are offered; what is removed goes to the
recycle bin, so it can be brought back. System files are never touched.
"""

import os
import sys
import tempfile
import time
from pathlib import Path

from send2trash import send2trash

from memo.features.base import (
    Feature,
    FeatureError,
    button,
    buttons,
    heading,
    item,
    items,
    note,
    text,
)
from memo.features.common import size
from memo.tools.base import Args, Risk, Tool, obj

TEMP_AGE = 86400
UNUSED_DAYS = 90
MAX_FILES = 20000
SEARCH_SECONDS = 20


def places() -> dict[str, tuple[Path, str, int]]:
    """id: (folder, title, how old in seconds a file must be)."""
    home = Path.home()
    found = {"temp": (Path(tempfile.gettempdir()), "Temporary files", TEMP_AGE)}
    if sys.platform == "win32":
        local = Path(os.environ.get("LOCALAPPDATA") or home / "AppData/Local")
        found["browser-chrome"] = (local / "Google/Chrome/User Data/Default/Cache",
                                   "Chrome cache", 0)
        found["browser-edge"] = (local / "Microsoft/Edge/User Data/Default/Cache",
                                 "Edge cache", 0)
        found["pip"] = (local / "pip/Cache", "Python package cache", 0)
        found["npm"] = (local / "npm-cache", "npm cache", 0)
    else:
        cache = home / ".cache"
        found["thumbnails"] = (cache / "thumbnails", "Thumbnail cache", 0)
        found["browser-chrome"] = (cache / "google-chrome", "Chrome cache", 0)
        found["browser-firefox"] = (cache / "mozilla", "Firefox cache", 0)
        found["pip"] = (cache / "pip", "Python package cache", 0)
        found["npm"] = (home / ".npm/_cacache", "npm cache", 0)
    found["downloads"] = (home / "Downloads", "Downloads not used for 90 days",
                          UNUSED_DAYS * 86400)
    return found


def files_in(folder: Path, age: int = 0):
    """(path, bytes) of the user's own files there; links are never followed."""
    if not folder.is_dir() or folder.is_symlink():
        return
    limit, deadline, count = time.time() - age, time.monotonic() + SEARCH_SECONDS, 0
    mine = os.getuid() if hasattr(os, "getuid") else None
    for current, _, names in os.walk(folder, followlinks=False):
        for name in names:
            path = Path(current) / name
            try:
                info = path.lstat()
            except OSError:
                continue
            if not (info.st_mode & 0o170000) == 0o100000:  # regular files only
                continue
            if (mine is not None and info.st_uid != mine) or \
                    (age and max(info.st_mtime, info.st_atime) > limit):
                continue
            yield path, info.st_size
            count += 1
            if count >= MAX_FILES or time.monotonic() > deadline:
                return


def large_folders(count: int = 10) -> list[tuple[str, int]]:
    deadline, found = time.monotonic() + SEARCH_SECONDS, []
    for folder in Path.home().iterdir():
        if folder.is_dir() and not folder.is_symlink() and time.monotonic() < deadline:
            found.append((folder.name, sum(n for _, n in files_in(folder))))
    return sorted(found, key=lambda f: -f[1])[:count]


class Cleanup(Feature):
    id = "cleanup"
    title = "System cleanup"
    summary = "Find temporary files and caches and free space safely"
    group = "System"

    def __init__(self, hub) -> None:
        super().__init__(hub)
        self.found: dict[str, list[tuple[Path, int]]] = {}
        self.shown = ""
        self.folders: list = []

    def scan(self) -> dict:
        self.found = {key: list(files_in(folder, age))
                      for key, (folder, _, age) in places().items()}
        self.found = {key: value for key, value in self.found.items() if value}
        return self.found

    def total(self, key: str) -> int:
        return sum(n for _, n in self.found.get(key, []))

    def clean(self, key: str) -> tuple[int, int]:
        """Move what was listed to the recycle bin. (files, bytes)"""
        if key not in self.found:
            raise FeatureError("Look for files first.")
        root = places()[key][0].resolve()
        count = freed = 0
        for path, n in self.found.pop(key):
            # Only what is still a plain file inside that folder.
            if path.is_symlink() or not path.is_file() or not path.resolve().is_relative_to(root):
                continue
            try:
                send2trash(path)
            except OSError:
                continue  # in use
            count, freed = count + 1, freed + n
        return count, freed

    def tools(self) -> list[Tool]:
        async def cleanup_report(args: Args) -> str:
            import asyncio

            await asyncio.to_thread(self.scan)
            titles = places()
            return "\n".join(f"{titles[k][1]}: {len(v)} files, {size(self.total(k))}"
                             for k, v in self.found.items()) or "Nothing to clean."

        return [Tool("cleanup_report",
                     "How much space temporary files and caches take; removes nothing.",
                     obj(), Risk.LOW, cleanup_report)]

    def page(self):
        titles = places()
        blocks = [
            note("Nothing is removed until you press its button. Removed files go to the "
                 "recycle bin; space is free after you empty it."),
            buttons(button("Look for files", "scan"), button("Largest folders", "folders")),
        ]
        if self.found:
            blocks.append(heading("Can be freed"))
            blocks.append(text(size(sum(self.total(k) for k in self.found))))
        for key, found in self.found.items():
            folder, title, _ = titles[key]
            blocks += [heading(title), items([item(
                str(folder), f"{len(found)} · {size(self.total(key))}",
                button("Details", "details", key=key),
                button("Move to recycle bin", "clean",
                       "Move these files to the recycle bin?", key=key))], "")]
            if self.shown == key:
                largest = sorted(found, key=lambda f: -f[1])[:100]
                blocks.append(text("\n".join(f"{size(n):>10}  {p}" for p, n in largest)))
        if self.folders:
            blocks += [heading("Largest folders"),
                       items([item(name, size(n)) for name, n in self.folders], "")]
        return blocks

    def act_scan(self, _):
        self.shown = ""
        return None if self.scan() else "Nothing to clean."

    def act_folders(self, _):
        self.folders = large_folders()

    def act_details(self, args):
        key = str(args.get("key", ""))
        self.shown = "" if self.shown == key else key

    def act_clean(self, args):
        count, freed = self.clean(str(args.get("key", "")))
        return {"message": "Moved to the recycle bin.", "output": f"{count} · {size(freed)}"}
