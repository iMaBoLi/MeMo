"""Start Ollama, which runs the command model on this computer, and prepare the model."""

import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

import httpx

# A copy of the chosen model with settings suited to commands.
ASSISTANT_MODEL = "memo-assistant"
PARAMETERS = {"num_ctx": 8192, "temperature": 0.2}
INSTALL_HELP = "Install Ollama from https://ollama.com/download, then start MeMo again."


class OllamaError(Exception):
    """A setup problem whose message is safe to show to the user."""


def find_program() -> str | None:
    if found := shutil.which("ollama"):
        return found
    # A fresh Windows install is not on PATH until the terminal is reopened.
    if sys.platform == "win32":
        path = Path(os.environ.get("LOCALAPPDATA", "")) / "Programs" / "Ollama" / "ollama.exe"
        if path.is_file():
            return str(path)
    return None


def is_running(url: str) -> bool:
    try:
        return httpx.get(f"{url}/api/version", timeout=2, trust_env=False).is_success
    except httpx.HTTPError:
        return False


def ensure_running(url: str) -> None:
    if is_running(url):
        return
    program = find_program()
    if not program:
        raise OllamaError(INSTALL_HELP)
    subprocess.Popen(
        [program, "serve"],
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        start_new_session=True,
    )
    for _ in range(30):
        time.sleep(1)
        if is_running(url):
            return
    raise OllamaError("Ollama did not start. Open the Ollama app, then start MeMo again.")


def _stream(url: str, path: str, body: dict) -> None:
    """Call a long-running Ollama operation and show its progress on one line."""
    try:
        with httpx.stream(
            "POST", f"{url}{path}", json=body, timeout=None, trust_env=False
        ) as response:
            response.raise_for_status()
            shown = ""
            for line in response.iter_lines():
                update = json.loads(line or "{}")
                if update.get("error"):
                    raise OllamaError(f"Ollama: {update['error']}")
                text = update.get("status", "")
                if total := update.get("total"):
                    text += f" {update.get('completed', 0) * 100 // total}%"
                if text != shown:
                    print(f"\r  {text:<70}", end="", flush=True)
                    shown = text
            print()
    except (httpx.HTTPError, ValueError) as error:
        raise OllamaError(
            "Could not download the model. Check your internet connection or VPN."
        ) from error


def ensure_model(url: str, model: str) -> None:
    """Download the model if needed and (re)create MeMo's copy of it."""
    installed = httpx.get(f"{url}/api/tags", timeout=10, trust_env=False).json().get("models", [])
    names = {entry.get("name") for entry in installed}
    if model not in names and f"{model}:latest" not in names:
        print(f"Downloading the command model {model} (only the first time).")
        _stream(url, "/api/pull", {"model": model})
    _stream(url, "/api/create", {"model": ASSISTANT_MODEL, "from": model, "parameters": PARAMETERS})


def warm_up(url: str) -> None:
    """Load the model into memory so the first command is not slow."""
    body = {"model": ASSISTANT_MODEL, "keep_alive": "30m"}
    httpx.post(f"{url}/api/generate", json=body, timeout=600, trust_env=False)
