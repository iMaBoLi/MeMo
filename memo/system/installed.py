"""The programs installed on this computer, from the menus of the system."""

import os
import re
import shlex
import shutil
import subprocess
import sys
import time
from pathlib import Path

from memo.core.text import normalize

_cache: tuple[float, list[dict[str, str]]] = (0.0, [])


def _desktop_folders() -> list[Path]:
    home = os.environ.get("XDG_DATA_HOME") or str(Path.home() / ".local/share")
    shared = os.environ.get("XDG_DATA_DIRS") or "/usr/local/share:/usr/share"
    folders = [home, *shared.split(":"), "/var/lib/snapd/desktop",
               "/var/lib/flatpak/exports/share"]
    return [Path(folder) / "applications" for folder in folders if folder]


def parse_desktop(text: str) -> dict[str, str] | None:
    """A .desktop file's [Desktop Entry]; None when it is not an application to show."""
    found: dict[str, str] = {}
    section = ""
    for line in text.splitlines():
        if line.startswith("["):
            section = line.strip()
        elif section == "[Desktop Entry]" and "=" in line:
            key, value = line.split("=", 1)
            found.setdefault(key.strip(), value.strip())
    hidden = found.get("NoDisplay") == "true" or found.get("Hidden") == "true"
    if found.get("Type") != "Application" or hidden or not found.get("Exec"):
        return None
    return {
        "name": found.get("Name", ""),
        "about": " ".join(
            found.get(key, "")
            for key in ("GenericName", "Comment", "Comment[fa]", "Name[fa]", "Keywords")
        ).strip(),
        "run": found["Exec"],
        "terminal": found.get("Terminal", ""),
    }


def scan() -> list[dict[str, str]]:
    """[{name, about, path, run}], one per name, sorted."""
    apps: dict[str, dict[str, str]] = {}
    if sys.platform == "win32":
        for base in (os.environ.get("APPDATA"), os.environ.get("PROGRAMDATA")):
            menu = Path(base or "") / "Microsoft/Windows/Start Menu/Programs"
            for link in menu.rglob("*.lnk") if base else []:
                if "uninstall" not in link.stem.lower():
                    apps.setdefault(
                        link.stem.lower(),
                        {"name": link.stem, "about": link.parent.name, "path": str(link),
                         "run": str(link)},
                    )
    else:
        for folder in _desktop_folders():
            for path in folder.glob("*.desktop") if folder.is_dir() else []:
                try:
                    entry = parse_desktop(path.read_text(encoding="utf-8", errors="replace"))
                except OSError:
                    continue
                if entry and entry["name"]:
                    apps.setdefault(entry["name"].lower(), {**entry, "path": str(path)})
    return sorted(apps.values(), key=lambda app: app["name"].lower())


def command_of(line: str) -> list[str]:
    """A .desktop Exec line as arguments, without its %f, %U and similar places."""
    return [part for part in shlex.split(line) if not re.fullmatch(r"%[a-zA-Z]", part)]


def launch(app: dict[str, str]) -> None:
    """Start it without a shell. Raises OSError."""
    if sys.platform == "win32":
        os.startfile(app["run"])  # type: ignore[attr-defined]
        return
    argv = command_of(app["run"])
    if app.get("terminal") == "true":
        terminal = shutil.which("x-terminal-emulator")
        if not terminal:
            raise OSError("No terminal was found.")
        argv = [terminal, "-e", *argv]
    subprocess.Popen(
        argv,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        start_new_session=True,
    )


def find(query: str) -> dict[str, str] | None:
    """The program a person means: by its name first, then by what it says it does."""
    global _cache
    at, apps = _cache
    if not apps or time.monotonic() - at > 60:
        _cache = (time.monotonic(), apps := scan())
    wanted = normalize(query).strip()
    words = wanted.split()
    if not words:
        return None

    def score(app) -> int:
        name = normalize(app["name"])
        if name == wanted:
            return 4
        if name.startswith(wanted):
            return 3
        if all(word in name for word in words):
            return 2
        return int(all(word in f"{name} {normalize(app['about'])}" for word in words))

    best = max(apps, key=lambda app: (score(app), -len(app["name"])), default=None)
    return best if best and score(best) else None
