"""Settings from environment variables and the .env file."""

import os
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
GEMINI_URL = "https://generativelanguage.googleapis.com/v1beta/openai/"
DEFAULT_MODEL = "gemini-helium"
FAST_MODEL = "gemini-3.5-flash-lite"


def read_env_file(path: Path) -> dict[str, str]:
    if not path.is_file():
        return {}
    values = {}
    for line in path.read_text(encoding="utf-8-sig").splitlines():
        key, separator, value = line.partition("=")
        if separator and not line.lstrip().startswith("#"):
            values[key.strip()] = value.strip().strip("\"'")
    return values


@dataclass(frozen=True)
class Settings:
    llm_base_url: str
    llm_api_key: str
    llm_model: str
    transcribe_model: str
    thinking: str
    host: str
    port: int
    data_dir: Path


def load_settings() -> Settings:
    env = {**read_env_file(ROOT / ".env"), **os.environ}
    base_url = env.get("LLM_BASE_URL") or GEMINI_URL
    model = env.get("LLM_MODEL") or DEFAULT_MODEL
    gemini = base_url == GEMINI_URL
    # Less thinking means faster replies; only gemini-helium accepts "minimal".
    thinking = env.get("LLM_THINKING") or (
        ("minimal" if model == DEFAULT_MODEL else "low") if gemini else ""
    )
    return Settings(
        llm_base_url=base_url,
        llm_api_key=env.get("LLM_API_KEY") or env.get("GEMINI_API_KEY", ""),
        llm_model=model,
        transcribe_model=env.get("TRANSCRIBE_MODEL") or (FAST_MODEL if gemini else model),
        thinking=thinking,
        host=env.get("MEMO_BIND") or "0.0.0.0",
        port=int(env.get("MEMO_PORT") or 8000),
        data_dir=Path(env.get("MEMO_DATA_DIR") or Path.home() / ".memo"),
    )
