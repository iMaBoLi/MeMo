"""Keeping tokens: the system's own protection where there is one, else a private file.

Windows: DPAPI (only this user on this computer can read it back). Linux: the desktop's
secret service through secret-tool. Without either, a file only the owner can read.
"""

import base64
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

DPAPI = "Windows data protection (DPAPI)"
SERVICE = "system secret service"
PLAIN = "a file only you can read (not encrypted)"


def _dpapi(data: bytes, protect: bool) -> bytes:
    import ctypes
    from ctypes import wintypes

    class Blob(ctypes.Structure):
        _fields_ = [("size", wintypes.DWORD), ("data", ctypes.POINTER(ctypes.c_char))]

    given = ctypes.create_string_buffer(data, len(data))
    source = Blob(len(data), ctypes.cast(given, ctypes.POINTER(ctypes.c_char)))
    found = Blob()
    call = ctypes.windll.crypt32.CryptProtectData if protect \
        else ctypes.windll.crypt32.CryptUnprotectData
    if not call(ctypes.byref(source), None, None, None, None, 0, ctypes.byref(found)):
        raise OSError("Windows could not protect the token.")
    try:
        return ctypes.string_at(found.data, found.size)
    finally:
        ctypes.windll.kernel32.LocalFree(found.data)


class Vault:
    def __init__(self, path: Path, system: bool = True) -> None:
        self.path = path
        self.system = system

    def _read(self) -> dict:
        try:
            return json.loads(self.path.read_text("utf-8"))
        except (OSError, ValueError):
            return {}

    def _write(self, found: dict) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        temporary = self.path.with_suffix(".tmp")
        # Private from the first byte, not only after a later chmod.
        temporary.unlink(missing_ok=True)
        handle = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(handle, "w", encoding="utf-8") as out:
            json.dump(found, out)
        os.replace(temporary, self.path)

    def _tool(self, *args: str, give: str = "") -> str | None:
        program = shutil.which("secret-tool") if self.system else None
        if not program or not os.environ.get("DBUS_SESSION_BUS_ADDRESS"):
            return None
        try:
            done = subprocess.run([program, *args], input=give, capture_output=True,
                                  text=True, timeout=20)
        except (OSError, subprocess.SubprocessError):
            return None
        return done.stdout if done.returncode == 0 else None

    def _key(self, name: str) -> tuple[str, ...]:
        return ("application", "memo", "file", str(self.path), "name", name)

    def set(self, name: str, secret: str) -> str:
        """Keeps the secret and says how."""
        self.delete(name)
        found = self._read()
        if self.system and sys.platform == "win32":
            found[name] = {"dpapi": base64.b64encode(
                _dpapi(secret.encode(), True)).decode()}
            how = DPAPI
        elif self._tool("store", "--label", f"MeMo: {name}", *self._key(name),
                        give=secret) is not None:
            found[name] = {"service": True}
            how = SERVICE
        else:
            found[name] = {"plain": secret}
            how = PLAIN
        self._write(found)
        return how

    def get(self, name: str) -> str:
        entry = self._read().get(name) or {}
        if "dpapi" in entry:
            return _dpapi(base64.b64decode(entry["dpapi"]), False).decode()
        if entry.get("service"):
            return (self._tool("lookup", *self._key(name)) or "").rstrip("\n")
        return entry.get("plain", "")

    def how(self, name: str) -> str:
        entry = self._read().get(name) or {}
        return DPAPI if "dpapi" in entry else SERVICE if entry.get("service") \
            else PLAIN if "plain" in entry else ""

    def delete(self, name: str) -> None:
        found = self._read()
        if entry := found.pop(name, None):
            if entry.get("service"):
                self._tool("clear", *self._key(name))
            self._write(found)
