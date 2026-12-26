"""Settings from environment variables and the .env file."""

import os
from dataclasses import dataclass
from pathlib import Path

from memo.llm.ollama import ASSISTANT_MODEL

ROOT = Path(__file__).resolve().parents[2]
GEMINI_URL = "https://generativelanguage.googleapis.com/v1beta/openai/"
DEFAULT_MODEL = "gemini-helium"
FAST_MODEL = "gemini-3.5-flash-lite"
OLLAMA_URL = "http://127.0.0.1:11434"
LOCAL_MODEL = "qwen3.5:4b"
STT_MODEL = "MohammadBeigi/faster-whisper-large-v3-turbo-persian-int8"
STT_MODEL_EN = "small"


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
    local: bool
    ollama_url: str
    local_model: str
    stt_model: str
    stt_model_en: str
    stt_device: str


def load_settings() -> Settings:
    env = {**read_env_file(ROOT / ".env"), **os.environ}
    local = (env.get("MEMO_AI") or "local").lower() != "gemini"
    ollama_url = (env.get("OLLAMA_URL") or OLLAMA_URL).rstrip("/")
    if local:  # the LLM_* settings belong to the online provider
        base_url, api_key, model = f"{ollama_url}/v1/", "", ASSISTANT_MODEL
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
    return Settings(
        llm_base_url=base_url,
        llm_api_key=api_key,
        llm_model=model,
        transcribe_model=transcribe_model,
        thinking=thinking,
        host=env.get("MEMO_BIND") or "0.0.0.0",
        port=int(env.get("MEMO_PORT") or 8000),
        data_dir=Path(env.get("MEMO_DATA_DIR") or Path.home() / ".memo"),
        local=local,
        ollama_url=ollama_url,
        local_model=env.get("LOCAL_MODEL") or LOCAL_MODEL,
        stt_model=env.get("STT_MODEL") or STT_MODEL,
        stt_model_en=env.get("STT_MODEL_EN") or STT_MODEL_EN,
        stt_device=env.get("STT_DEVICE") or "cpu",
    )
