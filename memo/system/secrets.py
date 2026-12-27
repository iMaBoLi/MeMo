"""Keys, kept apart from the settings file.

On Windows they are encrypted for the signed-in user (DPAPI). Elsewhere they are in a
file only that user can read; that file is not encrypted.
"""

import base64
import json
import sys
from pathlib import Path

from memo.core import atomic


def _file(folder: Path) -> Path:
    return folder / "config" / "secrets.json"


def _dpapi(data: bytes, protect: bool) -> bytes:
    import ctypes
    from ctypes import wintypes

    class Blob(ctypes.Structure):
        _fields_ = [("size", wintypes.DWORD), ("data", ctypes.POINTER(ctypes.c_char))]

    crypt, kernel = ctypes.windll.crypt32, ctypes.windll.kernel32
    buffer = ctypes.create_string_buffer(data, len(data))
    given = Blob(len(data), ctypes.cast(buffer, ctypes.POINTER(ctypes.c_char)))
    made = Blob()
    function = crypt.CryptProtectData if protect else crypt.CryptUnprotectData
    if not function(ctypes.byref(given), None, None, None, None, 0, ctypes.byref(made)):
        raise OSError("Windows could not protect the key")
    try:
        return ctypes.string_at(made.data, made.size)
    finally:
        kernel.LocalFree(made.data)


def _load(folder: Path) -> dict[str, str]:
    try:
        found = json.loads(_file(folder).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return found if isinstance(found, dict) else {}


def get(folder: Path, name: str) -> str:
    try:
        stored = base64.b64decode(_load(folder)[name])
        return (_dpapi(stored, False) if sys.platform == "win32" else stored).decode()
    except (KeyError, ValueError, OSError, TypeError):
        return ""


def set(folder: Path, name: str, value: str) -> None:
    kept = _load(folder)
    if value:
        data = value.encode()
        if sys.platform == "win32":
            data = _dpapi(data, True)
        kept[name] = base64.b64encode(data).decode()
    else:
        kept.pop(name, None)
    target = _file(folder)
    target.parent.mkdir(parents=True, exist_ok=True)
    atomic.write_text(target, json.dumps(kept), 0o600)
