"""Backup centre: scheduled, optionally encrypted copies of MeMo's settings and data.

A backup is a ZIP of the config and data folders. An encrypted one is that ZIP sealed
with AES-GCM under a key made from the password with scrypt.
"""

import base64
import hashlib
import io
import json
import os
import time
import zipfile
from datetime import datetime
from pathlib import Path

from memo.features.base import (
    Feature,
    FeatureError,
    field,
    form,
    item,
    items,
    note,
)
from memo.features.common import size
from memo.features.diagnostics import SETTINGS, SKIPPED, members, put_back, without_key
from memo.settings import config
from memo.tools.base import Args, Risk, Tool, obj

MAGIC = b"MEMOBK1\0"
# What the user can choose to include, by file name under data/.
PARTS = {
    "Settings": lambda name: name.startswith("config/"),
    "Memory": lambda name: name.endswith("memory.json"),
    "Notes and tasks": lambda name: name.endswith(("notes.txt", "tasks.json", "reminders.json")),
    "Everything else": lambda name: True,
}
EVERY = {"never": 0, "daily": 86400, "weekly": 7 * 86400}
OWN = "backup_center.json"  # holds the key for scheduled copies, so never inside one


def part_of(name: str) -> str:
    return next(label for label, test in PARTS.items() if test(name))


def key_of(password: str, salt: bytes) -> bytes:
    return hashlib.scrypt(password.encode(), salt=salt, n=2**15, r=8, p=1, dklen=32,
                          maxmem=64_000_000)


def seal(data: bytes, key: bytes, salt: bytes) -> bytes:
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM

    nonce = os.urandom(12)
    return MAGIC + salt + nonce + AESGCM(key).encrypt(nonce, data, MAGIC)


def unseal(data: bytes, password: str) -> bytes:
    from cryptography.exceptions import InvalidTag
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM

    if not data.startswith(MAGIC):
        return data
    if not password:
        raise FeatureError("This backup is encrypted: give its password.")
    salt, nonce, body = data[8:24], data[24:36], data[36:]
    try:
        return AESGCM(key_of(password, salt)).decrypt(nonce, body, MAGIC)
    except InvalidTag as error:
        raise FeatureError("The password is wrong, or the backup is damaged.") from error


def pack(base: Path, parts: list[str], keys: bool = False) -> bytes:
    """The chosen files with a list of their checksums. API keys only when keys is true."""
    buffer, sums = io.BytesIO(), {}
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        for top in ("config", "data"):
            for path in sorted((base / top).rglob("*")):
                relative = path.relative_to(base)
                name = relative.as_posix()
                if (not path.is_file() or path.is_symlink() or set(relative.parts) & set(SKIPPED)
                        or path.name == OWN or part_of(name) not in parts):
                    continue
                content = path.read_bytes()
                if name == SETTINGS and not keys:
                    content = without_key(content)
                sums[name] = hashlib.sha256(content).hexdigest()
                archive.writestr(name, content)
        archive.writestr("manifest.json", json.dumps(sums))
    return buffer.getvalue()


def opened(path: Path, password: str = "") -> tuple[zipfile.ZipFile, dict]:
    """The archive and its checksums, after checking that every file is intact."""
    if not path.is_file() or path.stat().st_size > 500_000_000:
        raise FeatureError("That backup does not exist.")
    try:
        archive = zipfile.ZipFile(io.BytesIO(unseal(path.read_bytes(), password)))
        if broken := archive.testzip():
            raise FeatureError(f"The backup is damaged: {broken}")
        names = members(archive)
        if "manifest.json" in archive.namelist():
            sums = json.loads(archive.read("manifest.json"))
        else:  # a backup from Diagnostics
            sums = {n: hashlib.sha256(archive.read(n)).hexdigest() for n in names}
        for name in names:
            if hashlib.sha256(archive.read(name)).hexdigest() != sums.get(name):
                raise FeatureError(f"The backup is damaged: {name}")
    except (zipfile.BadZipFile, ValueError) as error:
        raise FeatureError("That file is not a readable backup.") from error
    return archive, {n: sums[n] for n in names}


class BackupCenter(Feature):
    id = "backup"
    title = "Backup centre"
    summary = "Scheduled and encrypted backups, compared and restored piece by piece"
    group = "System"

    def __init__(self, hub) -> None:
        super().__init__(hub)
        self._next = 0.0

    def settings(self):
        return self.store({"folder": "", "every": "never", "keep": 10, "parts": list(PARTS),
                           "salt": "", "key": "", "last": 0}, "backup_center")

    def base(self) -> Path:
        return config.data_folder()

    def folder(self) -> Path:
        chosen = self.settings().load()["folder"]
        return Path(chosen).expanduser() if chosen else self.base() / "data" / "backups"

    def create(self) -> Path:
        saved = self.settings().load()
        where = self.folder()
        try:
            where.mkdir(parents=True, exist_ok=True)
            data = pack(self.base(), saved["parts"], keys=bool(saved["key"]))
            suffix = "zip"
            if saved["key"]:
                data = seal(data, base64.b64decode(saved["key"]),
                            base64.b64decode(saved["salt"]))
                suffix = "memobak"
            path = where / f"memo-{datetime.now():%Y%m%d-%H%M%S-%f}.{suffix}"
            temporary = path.with_suffix(".part")
            temporary.write_bytes(data)
            temporary.chmod(0o600)
            os.replace(temporary, path)
        except OSError as error:
            raise FeatureError(f"The backup could not be written: {error.strerror}") from error
        for old in self.found()[max(1, int(saved["keep"])):]:
            old.unlink(missing_ok=True)
        self.settings().save({**self.settings().load(), "last": time.time()})
        return path

    def found(self) -> list[Path]:
        """Newest first."""
        where = self.folder()
        if not where.is_dir():
            return []
        return sorted((p for p in where.glob("memo-*")
                       if p.suffix in (".zip", ".memobak")), reverse=True)

    def tick(self) -> None:
        if time.monotonic() < self._next:
            return
        self._next = time.monotonic() + 60
        saved = self.settings().load()
        if (wait := EVERY.get(saved["every"])) and time.time() - saved["last"] >= wait:
            try:
                self.create()
            except FeatureError as error:
                self.hub.emit("reminder", text=str(error))

    def compare(self, path: Path, password: str) -> str:
        _, then = opened(path, password)
        now_data = pack(self.base(), list(PARTS), keys=path.suffix == ".memobak")
        with zipfile.ZipFile(io.BytesIO(now_data)) as now_zip:
            now = json.loads(now_zip.read("manifest.json"))
        lines = [f"changed: {n}" for n in then if n in now and now[n] != then[n]]
        lines += [f"only in the backup: {n}" for n in then if n not in now]
        lines += [f"new since the backup: {n}" for n in now if n not in then]
        return "\n".join(sorted(lines)) or "No differences."

    def restore(self, path: Path, password: str, parts: list[str]) -> int:
        """Put the chosen parts back; what is there now is backed up first. Nothing is removed."""
        archive, sums = opened(path, password)
        chosen = [n for n in sums if part_of(n) in parts and Path(n).name != OWN]
        if not chosen:
            raise FeatureError("The backup holds nothing of what you chose.")
        content = {n: archive.read(n) for n in chosen}
        self.create()
        for name, data in content.items():
            put_back(self.base(), name, data)
        return len(chosen)

    def tools(self) -> list[Tool]:
        async def backup_now(args: Args) -> str:
            return f"Saved a backup to {self.create()}."

        return [Tool("backup_now", "Back up MeMo's settings and data to the chosen folder.",
                     obj(), Risk.LOW, backup_now)]

    def page(self):
        saved = self.settings().load()
        found = self.found()[:20]
        names = [p.name for p in found]
        blocks = [
            form("setup", "Save",
                 field("folder", "Folder (empty: inside MeMo)", "folder", saved["folder"]),
                 field("every", "Automatically", "select", saved["every"], list(EVERY)),
                 field("keep", "Copies to keep", "number", saved["keep"]),
                 *[field(f"part{n}", label, "check", label in saved["parts"])
                   for n, label in enumerate(PARTS)]),
            form("password", "Set password",
                 field("password", "Password (empty: no encryption)", "password")),
            note("Encrypted backups cannot be opened without the password."
                 if saved["key"] else "Backups are not encrypted."),
            items([item(p.name, size(p.stat().st_size), badge="Encrypted"
                        if p.suffix == ".memobak" else "") for p in found],
                  "There are no backups yet."),
            form("now", "Back up now"),
        ]
        if names:
            blocks += [
                form("check", "Check", field("name", "Backup", "select", names[0], names),
                     field("password", "Password", "password")),
                form("compare", "Compare with now",
                     field("name", "Backup", "select", names[0], names),
                     field("password", "Password", "password")),
                form("restore", "Restore", field("name", "Backup", "select", names[0], names),
                     field("password", "Password", "password"),
                     *[field(f"part{n}", label, "check", False)
                       for n, label in enumerate(PARTS)]),
            ]
        return blocks

    def act_setup(self, args):
        every = args.get("every") if args.get("every") in EVERY else "never"
        parts = [label for n, label in enumerate(PARTS) if args.get(f"part{n}")]
        if not parts:
            raise FeatureError("Choose what to back up.")
        self.settings().save({**self.settings().load(), "folder": str(args.get("folder", "")),
                              "every": every, "keep": max(1, min(100, int(args.get("keep") or 10))),
                              "parts": parts})
        return "Saved."

    def act_password(self, args):
        password = str(args.get("password", ""))
        saved = self.settings().load()
        if password and len(password) < 8:
            raise FeatureError("Use at least 8 characters.")
        salt = os.urandom(16)
        saved["salt"] = base64.b64encode(salt).decode() if password else ""
        saved["key"] = base64.b64encode(key_of(password, salt)).decode() if password else ""
        self.settings().save(saved)
        return "Saved."

    def _chosen(self, args) -> Path:
        path = next((p for p in self.found() if p.name == args.get("name")), None)
        if not path:
            raise FeatureError("That backup does not exist.")
        return path

    def act_now(self, _):
        return {"message": "Saved.", "output": str(self.create())}

    def act_check(self, args):
        _, sums = opened(self._chosen(args), str(args.get("password", "")))
        return f"The backup is intact: {len(sums)} files."

    def act_compare(self, args):
        return {"output": self.compare(self._chosen(args), str(args.get("password", "")))}

    def act_restore(self, args):
        parts = [label for n, label in enumerate(PARTS) if args.get(f"part{n}")]
        count = self.restore(self._chosen(args), str(args.get("password", "")), parts)
        return f"{count} files restored. Start MeMo again."
