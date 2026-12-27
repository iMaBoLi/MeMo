"""Settings and where things are kept: defaults, then settings.json, then the environment.

Everything MeMo downloads or creates stays next to the program:

    MeMo.exe
    config/    settings.json
    data/      memory and other things the user saved
    models/    the AI models
    engine/    the program that runs them
    logs/      actions and errors
"""

import json
import os
import sys
from dataclasses import dataclass
from pathlib import Path

from memo.ai import custom_models, hardware
from memo.ai.engine import ASSISTANT_MODEL
from memo.ai.models import CATALOG
from memo.core import atomic
from memo.system import secrets
from memo.voice import languages
from memo.voice.wake import DEFAULT_NAMES  # noqa: F401 - used by preferences

FROZEN = getattr(sys, "frozen", False)  # running as MeMo.exe
SOURCE = Path(__file__).resolve().parents[2]  # the checkout, when not built
FOLDERS = ("config", "data", "models", "engine", "logs")
GEMINI_URL = "https://generativelanguage.googleapis.com/v1beta/openai/"
DEFAULT_MODEL = "gemini-helium"
FAST_MODEL = "gemini-3.5-flash-lite"
# The settings the app's own settings screen may change.
SAVED = ("MEMO_AI", "LLM_API_KEY", "LOCAL_MODEL", "STT_MODEL", "LOCAL_GPU", "MEMO_LANGUAGE")


def data_folder() -> Path:
    """The folder that holds all of the folders above."""
    if chosen := os.environ.get("MEMO_DATA_DIR"):
        return Path(chosen)
    return Path(sys.executable).resolve().parent if FROZEN else SOURCE / "portable"


def settings_file() -> Path:
    return data_folder() / "config" / "settings.json"


def protected_paths() -> list[Path]:
    """What file tools must never touch: the program, its settings and its keys."""
    base = data_folder()
    kept = [base / name for name in FOLDERS]
    if not FROZEN:
        return [SOURCE, *kept]
    return [Path(sys.executable).resolve(), base / "_internal", *kept]


_read: tuple[tuple, dict[str, str]] = ((), {})  # the file is asked for many times a second


def read_saved() -> dict[str, str]:
    global _read
    path = settings_file()
    try:
        found = path.stat()
        stamp = (path, found.st_mtime_ns, found.st_size, found.st_ino)
        if _read[0] != stamp:
            saved = json.loads(path.read_text(encoding="utf-8-sig"))  # Notepad adds a BOM
            if not isinstance(saved, dict):
                saved = {}
            _read = (stamp, {k: v for k, v in saved.items() if isinstance(v, str)})
    except (OSError, ValueError):
        return {}
    return dict(_read[1])


def save(values: dict[str, str]) -> None:
    merged = {**read_saved(), **{key: value for key, value in values.items() if key in SAVED}}
    # The key never goes into the settings file, not even one written there by hand.
    if key := merged.pop("LLM_API_KEY", ""):
        secrets.set(data_folder(), "LLM_API_KEY", key)
    write(merged)


def write(merged: dict[str, str]) -> None:
    path = settings_file()
    path.parent.mkdir(parents=True, exist_ok=True)
    atomic.write_text(path, json.dumps(merged, indent=2), 0o600)


def _known(name: str | None, kind: str, default: str) -> str:
    """A catalog id; old spellings like qwen3.5:2b still work."""
    name = name or ""
    if not name.startswith("custom:"):
        name = name.lower().replace(":", "-")
    return name if name in CATALOG and CATALOG[name].kind == kind else default


def _model(chosen: str | None, kind: str, recommended: str, data_dir: Path) -> str:
    """The user's choice; otherwise what is already downloaded, else the recommendation."""
    if chosen:
        return _known(chosen, kind, recommended)
    if not CATALOG[recommended].missing(data_dir):
        return recommended
    installed = [
        model for model in CATALOG.values() if model.kind == kind and not model.missing(data_dir)
    ]
    return max(installed, key=lambda model: model.size).id if installed else recommended


def _speech(chosen: str | None, language: str, recommended: str, data_dir: Path) -> str:
    """As _model, but never a model that does not understand the chosen language."""
    name = _model(chosen, "stt", recommended, data_dir)
    if languages.supports(CATALOG[name].languages, language):
        return name
    able = [
        model
        for model in CATALOG.values()
        if model.kind == "stt" and languages.supports(model.languages, language)
    ]
    installed = [model for model in able if not model.missing(data_dir)]
    if installed:
        return max(installed, key=lambda model: model.size).id
    if languages.supports(CATALOG[recommended].languages, language):
        return recommended
    return "whisper-small"


@dataclass(frozen=True)
class Settings:
    llm_base_url: str
    llm_api_key: str
    llm_model: str
    transcribe_model: str
    thinking: str
    data_dir: Path
    local: bool
    local_model: str
    local_gpu: str
    stt_model: str
    stt_device: str
    language: str


def load_settings() -> Settings:
    if read_saved().get("LLM_API_KEY"):
        save({})  # moves a key written in the settings file to where keys are kept
    env = {**read_saved(), **os.environ}
    local = (env.get("MEMO_AI") or "local").lower() != "gemini"
    if local:  # the LLM_* settings belong to the online provider
        base_url, api_key, model = "", "", ASSISTANT_MODEL  # address is set at start
        transcribe_model, thinking = model, "none"
    else:
        base_url = env.get("LLM_BASE_URL") or GEMINI_URL
        api_key = (env.get("LLM_API_KEY") or secrets.get(data_folder(), "LLM_API_KEY")
                   or env.get("GEMINI_API_KEY", ""))
        model = env.get("LLM_MODEL") or DEFAULT_MODEL
        gemini = base_url == GEMINI_URL
        transcribe_model = env.get("TRANSCRIBE_MODEL") or (FAST_MODEL if gemini else model)
        # Less thinking means faster replies; only gemini-helium accepts "minimal".
        thinking = env.get("LLM_THINKING") or (
            ("minimal" if model == DEFAULT_MODEL else "low") if gemini else ""
        )
    data_dir = data_folder()
    custom_models.load(data_dir / "config" / "custom_models.json")
    language = languages.known(env.get("MEMO_LANGUAGE"))
    best = hardware.recommend(hardware.detect(), language, hardware.free_disk_gb(data_dir))
    return Settings(
        llm_base_url=base_url,
        llm_api_key=api_key,
        llm_model=model,
        transcribe_model=transcribe_model,
        thinking=thinking,
        data_dir=data_dir,
        local=local,
        local_model=_model(env.get("LOCAL_MODEL"), "llm", best.llm, data_dir),
        local_gpu=env.get("LOCAL_GPU") or "auto",
        stt_model=_speech(env.get("STT_MODEL"), language, best.speech, data_dir),
        stt_device=env.get("STT_DEVICE") or "auto",
        language=language,
    )
