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

    def pair(self, name: str) -> str:
        """Create a token for a device, replacing any previous one."""
        token = secrets.token_urlsafe(32)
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
