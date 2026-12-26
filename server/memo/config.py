"""Settings: defaults, then .env (source checkouts), then settings.json, then the environment."""

import json
import os
import sys
from dataclasses import dataclass
from pathlib import Path

from memo import hardware
from memo.llm.engine import ASSISTANT_MODEL
from memo.models import CATALOG
from memo.wake import DEFAULT_NAMES

FROZEN = getattr(sys, "frozen", False)  # running as MeMo.exe
# What file tools must never touch: the program itself.
ROOT = Path(sys.executable) if FROZEN else Path(__file__).resolve().parents[2]
GEMINI_URL = "https://generativelanguage.googleapis.com/v1beta/openai/"
DEFAULT_MODEL = "gemini-helium"
FAST_MODEL = "gemini-3.5-flash-lite"
STT_MODEL = "persian-turbo"
STT_MODEL_EN = "whisper-small"
# The settings the app's own settings screen may change.
SAVED = (
    "MEMO_AI",
    "LLM_API_KEY",
    "LOCAL_MODEL",
    "STT_MODEL",
    "LOCAL_GPU",
    "MEMO_LANGUAGE",
    "WAKE_WORD",
    "WAKE_NAME",
)


def read_env_file(path: Path) -> dict[str, str]:
    if not path.is_file():
        return {}
    values = {}
    for line in path.read_text(encoding="utf-8-sig").splitlines():
        key, separator, value = line.partition("=")
        if separator and not line.lstrip().startswith("#"):
            values[key.strip()] = value.strip().strip("\"'")
    return values


def data_folder() -> Path:
    return Path(os.environ.get("MEMO_DATA_DIR") or Path.home() / ".memo")


def read_saved() -> dict[str, str]:
    try:
        return json.loads((data_folder() / "settings.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def save(values: dict[str, str]) -> None:
    merged = {**read_saved(), **{key: value for key, value in values.items() if key in SAVED}}
    path = data_folder() / "settings.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(merged, indent=2), encoding="utf-8")
    os.chmod(path, 0o600)


def _known(name: str | None, kind: str, default: str) -> str:
    """A catalog id; old spellings like qwen3.5:2b still work."""
    name = (name or "").lower().replace(":", "-")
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
    wake: bool
    wake_name: str


def load_settings() -> Settings:
    from_file = {} if FROZEN else read_env_file(ROOT / ".env")
    env = {**from_file, **read_saved(), **os.environ}
    local = (env.get("MEMO_AI") or "local").lower() != "gemini"
    if local:  # the LLM_* settings belong to the online provider
        base_url, api_key, model = "", "", ASSISTANT_MODEL  # address is set at start
        transcribe_model, thinking = model, "none"
    else:
        base_url = env.get("LLM_BASE_URL") or GEMINI_URL
        api_key = env.get("LLM_API_KEY") or env.get("GEMINI_API_KEY", "")
        model = env.get("LLM_MODEL") or DEFAULT_MODEL
        gemini = base_url == GEMINI_URL
        transcribe_model = env.get("TRANSCRIBE_MODEL") or (FAST_MODEL if gemini else model)
        # Less thinking means faster replies; only gemini-helium accepts "minimal".
        thinking = env.get("LLM_THINKING") or (
            ("minimal" if model == DEFAULT_MODEL else "low") if gemini else ""
        )
    data_dir = data_folder()
    language = "English" if env.get("MEMO_LANGUAGE") == "English" else "Persian"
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
        stt_model=_model(env.get("STT_MODEL"), "stt", best.speech, data_dir),
        stt_device=env.get("STT_DEVICE") or "cpu",
        language=language,
        wake=(env.get("WAKE_WORD") or "on").lower() != "off",
        wake_name=env.get("WAKE_NAME") or DEFAULT_NAMES,
    )
