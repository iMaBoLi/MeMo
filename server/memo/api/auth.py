"""Per-device access tokens. Only token hashes are stored."""

import hashlib
import hmac
import json
import os
import secrets
from pathlib import Path


def _digest(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


class DeviceStore:
    def __init__(self, path: Path) -> None:
        self._path = path

    def devices(self) -> dict[str, str]:
        # Read on every call so that revoking works while the server is running.
        if not self._path.is_file():
            return {}
        return json.loads(self._path.read_text(encoding="utf-8"))

    def _save(self, devices: dict[str, str]) -> None:
        self._path.parent.mkdir(parents=True, exist_ok=True)
        self._path.write_text(json.dumps(devices, indent=2), encoding="utf-8")
        os.chmod(self._path, 0o600)

    def _connected(self) -> set[str]:
        path = self._path.with_name("connected.json")
        return set(json.loads(path.read_text(encoding="utf-8"))) if path.is_file() else set()

    def _set_connected(self, names: set[str]) -> None:
        self._path.parent.mkdir(parents=True, exist_ok=True)
        path = self._path.with_name("connected.json")
        path.write_text(json.dumps(sorted(names)), encoding="utf-8")

    def mark_connected(self, name: str) -> None:
        self._set_connected(self._connected() | {name})

    def has_connected_phone(self) -> bool:
        """Whether any paired phone has ever logged in with its current token."""
        return bool(self._connected() & set(self.devices()))

    def pair(self, name: str) -> str:
        """Create a token for a device, replacing any previous one."""
        token = secrets.token_urlsafe(32)
        self._set_connected(self._connected() - {name})
        self._save({**self.devices(), name: _digest(token)})
        return token

    def revoke(self, name: str) -> bool:
        devices = self.devices()
        if devices.pop(name, None) is None:
            return False
        self._save(devices)
        return True

    def verify(self, token: str) -> str | None:
        """Return the device name the token belongs to, if any."""
        digest = _digest(token)
        for name, stored in self.devices().items():
            if hmac.compare_digest(stored, digest):
                return name
        return None
