"""Health of MeMo's parts, a report to send, and backups of settings and data."""

import json
import platform
import shutil
import socket
import sys
import time
import zipfile
from datetime import datetime
from pathlib import Path

from memo import __version__
from memo.core.audit import redact
from memo.features.base import (
    Feature,
    FeatureError,
    button,
    buttons,
    heading,
    item,
    items,
    note,
)
from memo.settings import config, settings_file

KEPT = 10
# Data files and the type each must hold.
BACKED = ("config", "data")
SKIPPED = ("backups", "browser", "webview", "meetings", "screenshots", "undo")


def online(timeout: float = 2) -> bool:
    """Whether a well-known address can be reached; nothing is sent."""
    for host in ("1.1.1.1", "8.8.8.8"):
        try:
            socket.create_connection((host, 443), timeout=timeout).close()
            return True
        except OSError:
            continue
    return False


def damaged(base: Path) -> list[Path]:
    """Settings and data files that can no longer be read."""
    found = []
    for folder in BACKED:
        for path in sorted((base / folder).rglob("*.json")):
            if any(part in SKIPPED for part in path.parts[len(base.parts):]):
                continue
            try:
                json.loads(path.read_text(encoding="utf-8-sig"))
            except (OSError, ValueError):
                found.append(path)
    return found


SETTINGS = "config/settings.json"
SECRET = "LLM_API_KEY"


def without_key(content: bytes) -> bytes:
    """The settings file without the API keys, for a copy that is not encrypted."""
    try:
        found = json.loads(content.decode("utf-8-sig"))
        found.pop(SECRET, None)
        return json.dumps(found, indent=2).encode()
    except (ValueError, AttributeError):
        return b"{}"


def put_back(base: Path, name: str, data: bytes) -> None:
    """Restore one file. The API keys on this computer stay when the copy has none."""
    target = base / name
    target.parent.mkdir(parents=True, exist_ok=True)
    if name == SETTINGS:
        try:
            found = json.loads(data.decode("utf-8-sig"))
            current = json.loads(target.read_text("utf-8-sig")).get(SECRET)
            if current and not found.get(SECRET):
                data = json.dumps({**found, SECRET: current}, indent=2).encode()
        except (OSError, ValueError, AttributeError):
            pass
    target.write_bytes(data)
    if name == SETTINGS:
        target.chmod(0o600)


def backup(base: Path, target: Path) -> int:
    count = 0
    with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as archive:
        for folder in BACKED:
            for path in (base / folder).rglob("*"):
                relative = path.relative_to(base)
                if path.is_file() and not path.is_symlink() and not set(relative.parts) & set(
                        SKIPPED):
                    name = relative.as_posix()
                    if name == SETTINGS:
                        archive.writestr(name, without_key(path.read_bytes()))
                    else:
                        archive.write(path, name)
                    count += 1
    return count


def members(archive: zipfile.ZipFile) -> list[str]:
    """Only MeMo's own folders, and nothing that climbs out of them."""
    return [n for n in archive.namelist()
            if n.split("/")[0] in BACKED and ".." not in n.split("/") and not n.endswith("/")]


class Diagnostics(Feature):
    id = "diagnostics"
    title = "Diagnostics and recovery"
    summary = "Check MeMo's parts, back up and restore"
    group = "System"

    def __init__(self, hub) -> None:
        super().__init__(hub)
        self.was_online: bool | None = None
        self._next = 0.0

    def folder(self) -> Path:
        path = self.hub.data_dir / "data" / "backups"
        path.mkdir(parents=True, exist_ok=True)
        return path

    def check(self) -> list[tuple[str, bool, str]]:
        controller, base = self.hub.controller, self.hub.data_dir
        settings = config.load_settings()
        from memo.controller import missing

        needs = missing(settings)
        microphone = controller._microphone is not None
        bad = damaged(base)
        free = shutil.disk_usage(base if base.exists() else Path.home()).free / 1e9
        rows = [
            ("AI models", not needs, ", ".join(n["name"] for n in needs) or settings.llm_model),
            ("AI engine", controller._phase == "ready", controller._error or controller._phase),
            ("Voice service", microphone and controller.listening,
             "listening" if controller.listening else "off"),
            ("Settings files", not bad, ", ".join(p.name for p in bad) or "ok"),
            ("Disk space", free > 2, f"{free:.1f} GB"),
        ]
        broken = self.hub.failures
        rows.append(("Modules", not broken, "\n".join(broken.values()) or
                     f"{len(self.hub.features)} loaded"))
        return rows

    def report(self) -> str:
        """For sending to a developer: no keys, no commands, no file names of the user."""
        log_file = self.hub.data_dir / "logs" / "memo.log"
        tail = log_file.read_text("utf-8", errors="replace")[-4000:] if log_file.is_file() else ""
        lines = [f"MeMo {__version__}", f"{platform.system()} {platform.release()}",
                 f"Python {sys.version.split()[0]}"]
        lines += [f"{name}: {'ok' if ok else 'PROBLEM'} ({detail})"
                  for name, ok, detail in self.check()]
        text = "\n".join(lines) + "\n\nLog:\n" + tail.replace(str(Path.home()), "~")
        return str(redact(text))

    def save_backup(self) -> Path:
        target = self.folder() / f"memo-{datetime.now():%Y%m%d-%H%M%S-%f}.zip"
        backup(self.hub.data_dir, target)
        for old in sorted(self.folder().glob("memo-*.zip"))[:-KEPT]:
            old.unlink()
        return target

    def restore(self, name: str, only_damaged: bool = False) -> int:
        source = self.folder() / Path(name).name
        base = self.hub.data_dir
        bad = {p.relative_to(base).as_posix() for p in damaged(base)}
        if not zipfile.is_zipfile(source):
            raise FeatureError("That backup is damaged.")
        with zipfile.ZipFile(source) as archive:
            if archive.testzip():
                raise FeatureError("That backup is damaged.")
            wanted = [n for n in members(archive) if not only_damaged or n in bad]
            self.save_backup()  # what is replaced can be brought back
            for member in wanted:
                put_back(base, member, archive.read(member))
        return len(wanted)

    def tick(self) -> None:
        if time.monotonic() < self._next or not self.hub.controller._assistant:
            return
        if config.load_settings().local:
            return  # nothing leaves a local MeMo unless the user asks for it
        self._next = time.monotonic() + 30
        import threading

        def look():
            now = online()
            if self.was_online is not None and now != self.was_online:
                self.hub.emit("reminder", text="The internet is back." if now
                              else "No internet; local features keep working.")
            self.was_online = now

        threading.Thread(target=look, daemon=True).start()

    def available(self) -> list[tuple[str, bool]]:
        local = config.load_settings().local
        return [("Voice commands and computer control", local),
                ("Files, notes, tasks and workflows", True),
                ("Summaries and translation", local),
                ("Web search, browsing and model downloads", bool(self.was_online))]

    def page(self):
        rows = [item(name, detail, badge="OK" if ok else "Problem")
                for name, ok, detail in self.check()]
        now = self.was_online if self.was_online is not None else online()
        self.was_online = now
        blocks = [
            items(rows, ""),
            heading("Without internet"),
            items([item(name, "", badge="Works" if ok else "Needs internet")
                   for name, ok in self.available()], ""),
            buttons(button("Back up now", "backup"), button("Report", "report"),
                    button("Repair damaged files", "repair",
                           "Restore damaged files from the last backup?")),
            buttons(button("Check all modules", "modules"),
                    button("Reset settings", "reset",
                           "Put every setting back to its default? A backup is made first.")),
            note("Backups hold settings and your data. Nothing is deleted without asking."),
            items([item(p.name, f"{p.stat().st_size // 1024} KB",
                        button("Restore", "restore", "Replace settings and data with this "
                               "backup?", name=p.name))
                   for p in sorted(self.folder().glob("memo-*.zip"), reverse=True)],
                  "No backups yet."),
        ]
        return blocks

    def check_modules(self) -> list[str]:
        """Draw every page and build every tool; the technical side of what fails."""
        found = []
        self.hub.failures.clear()
        for feature in list(self.hub.features.values()):
            if feature is self:
                continue
            try:
                feature.tools()
                json.dumps(feature.page())
            except FeatureError:
                pass  # a message meant for the user, such as a missing program
            except Exception as error:
                found.append(self.hub.failed(feature.id, "page", error))
        return found

    def act_modules(self, args):
        found = self.check_modules()
        total = len(self.hub.features)
        return {"message": "Checked.",
                "output": "\n".join(found) or f"{total} / {total}: OK"}

    def act_reset(self, args):
        """Every setting back to how MeMo ships it; keys and your data stay."""
        self.save_backup()
        key = config.read_saved().get(SECRET, "")
        config.write({**settings_file.defaults(), SECRET: key})
        return "Restored. Restart MeMo to use it."

    def act_backup(self, args):
        self.save_backup()
        return "Saved."

    def act_report(self, args):
        return {"output": self.report()}

    def act_restore(self, args):
        self.restore(str(args.get("name", "")))
        return "Restored. Restart MeMo to use it."

    def act_repair(self, args):
        backups = sorted(self.folder().glob("memo-*.zip"))
        if not backups:
            raise FeatureError("No backups yet.")
        count = self.restore(backups[-1].name, only_damaged=True)
        return "Restored. Restart MeMo to use it." if count else "Nothing needed repair."
