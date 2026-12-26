"""Interactive setup: AI models (or API keys) and phone pairing."""

import getpass
import os
import sys
from pathlib import Path

import httpx
import segno

from memo.api.auth import DeviceStore
from memo.config import ROOT, Settings, load_settings
from memo.llm import ollama
from memo.llm.client import split_keys
from memo.llm.speech import LocalTranscriber
from memo.network import lan_addresses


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


def ask_api_keys(settings: Settings) -> None:
    """Add one or more keys to the ones already saved."""
    keys = split_keys(settings.llm_api_key)
    print("Get Gemini API keys from https://aistudio.google.com/apikey")
    print(f"Saved keys: {len(keys)}. Paste one key at a time; input stays hidden.")
    while True:
        prompt = "Key (empty to finish): " if keys else "Key: "
        key = getpass.getpass(prompt).strip()
        if not key:
            if keys:
                return
            continue
        if key in keys:
            print("That key is already saved.")
        elif problem := check_key(settings.llm_base_url, key):
            print(problem)
        else:
            keys.append(key)
            write_env(ROOT / ".env", {"LLM_API_KEY": ",".join(keys)})
            print(f"Saved. Keys: {len(keys)}.")


def pair(settings: Settings, store: DeviceStore, name: str) -> None:
    """Pair a phone and show the link to open, as a QR code and as text."""
    addresses = lan_addresses()
    token = store.pair(name)
    if not addresses:
        print("\nThis computer is not connected to a Wi-Fi or cable network.")
        print(f"On this computer only: https://127.0.0.1:{settings.port}/#token={token}")
        return
    link = f"https://{addresses[0]}:{settings.port}/#token={token}"
    print("\n  Connect the phone to the same Wi-Fi, then scan this with its camera.")
    print("  The code is secret: do not share it.\n")
    segno.make(link).terminal(compact=True, border=2)
    print(f"\n  {link}\n")
    print("  The browser will warn about the certificate once, because MeMo made it itself.")
    print("  Choose Advanced, then Proceed (on iPhone: Show Details, visit this website).\n")
    for other in addresses[1:]:
        print(f"  If that does not open, try the address {other} instead of {addresses[0]}.")


def prepare_local(settings: Settings) -> None:
    """Download whatever the two local models are still missing."""
    try:
        ollama.ensure_running(settings.ollama_url)
        ollama.ensure_model(settings.ollama_url, settings.local_model)
    except ollama.OllamaError as error:
        sys.exit(str(error))
    print("Loading the speech model (the first time downloads about 800 MB).")
    speech = LocalTranscriber(settings.stt_model, settings.stt_model_en, settings.stt_device)
    try:
        speech.load()
    except Exception as error:  # download and load errors come in many types
        sys.exit(f"Could not load the speech model. Check your internet or VPN.\n{error}")


def run_setup(store: DeviceStore) -> None:
    settings = load_settings()
    if settings.local:
        prepare_local(settings)
    elif not settings.llm_api_key:
        ask_api_keys(settings)
    if store.has_connected_phone():
        print("Your phone is already paired. For a new QR code: uv run memo pair phone")
    else:
        # The token is stored only as a hash, so showing a QR again needs a new one.
        pair(settings, store, "phone")
