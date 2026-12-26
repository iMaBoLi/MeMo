"""Interactive setup: API key, phone pairing, and secure remote access."""

import getpass
import json
import os
import shutil
import subprocess
from pathlib import Path

import httpx
import segno

from memo.api.auth import DeviceStore
from memo.config import ROOT, Settings, load_settings


def write_env(path: Path, values: dict[str, str]) -> None:
    """Set keys in the .env file, keeping every other line."""
    lines = path.read_text(encoding="utf-8-sig").splitlines() if path.is_file() else []
    remaining = dict(values)
    for index, line in enumerate(lines):
        key = line.partition("=")[0].strip()
        if key in remaining:
            lines[index] = f"{key}={remaining.pop(key)}"
    lines += [f"{key}={value}" for key, value in remaining.items()]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    os.chmod(path, 0o600)


def check_key(base_url: str, key: str) -> str | None:
    """Return why the key does not work, or None if it does."""
    try:
        response = httpx.get(
            base_url.rstrip("/") + "/models",
            headers={"Authorization": f"Bearer {key}"},
            timeout=20,
        )
    except httpx.HTTPError:
        return "Could not reach the AI provider. Check your internet connection or VPN."
    if response.is_success:
        return None
    return f"The key was not accepted (HTTP {response.status_code})."


def ask_api_key(settings: Settings) -> None:
    print("Get a Gemini API key from https://aistudio.google.com/apikey")
    while True:
        key = getpass.getpass("Paste the key (it stays hidden), then press Enter: ").strip()
        if not key:
            continue
        problem = check_key(settings.llm_base_url, key)
        if problem is None:
            write_env(ROOT / ".env", {"LLM_API_KEY": key})
            print("Key saved.")
            return
        print(problem)


def tailscale_address(port: int) -> str | None:
    """Publish the server inside the user's tailnet and return its HTTPS address."""
    tailscale = shutil.which("tailscale")
    if not tailscale:
        # The Windows installer does not always add Tailscale to PATH.
        windows = Path(os.environ.get("ProgramFiles", "")) / "Tailscale" / "tailscale.exe"
        tailscale = str(windows) if windows.is_file() else None
    if not tailscale:
        return None
    # Output is left visible: Tailscale may print a link to enable HTTPS.
    if subprocess.run([tailscale, "serve", "--bg", str(port)]).returncode != 0:
        return None
    status = subprocess.run([tailscale, "status", "--json"], capture_output=True, encoding="utf-8")
    try:
        name = json.loads(status.stdout)["Self"]["DNSName"].rstrip(".")
    except (ValueError, KeyError, TypeError):
        return None
    return f"https://{name}" if name else None


def pair(settings: Settings, store: DeviceStore, name: str) -> None:
    """Pair a phone and show the link to open, as text and as a QR code."""
    address = tailscale_address(settings.port)
    token = store.pair(name)
    if address is None:
        print(
            "\nTailscale is not ready, so the phone cannot connect yet. Install it from "
            "https://tailscale.com/download on both devices, then run this again."
        )
        print(f"On this computer only: http://127.0.0.1:{settings.port}/#token={token}")
        return
    link = f"{address}/#token={token}"
    print("\nScan this with your phone's camera. It is secret: do not share it.\n")
    segno.make(link).terminal(compact=True, border=2)
    print(f"\n{link}\n")


def run_setup(store: DeviceStore) -> None:
    settings = load_settings()
    if not settings.llm_api_key:
        ask_api_key(settings)
    if store.has_connected_phone():
        print("Your phone is already paired. For a new QR code: uv run memo pair phone")
    else:
        # The token is stored only as a hash, so showing a QR again needs a new one.
        pair(settings, store, "phone")
