"""Run MeMo: listen to the computer's microphone and carry out what is said."""

import logging
import os
import sys
import threading

from memo.assistant import Assistant
from memo.audio import Microphone
from memo.config import Settings, load_settings
from memo.core.audit import AuditLog
from memo.llm import engine
from memo.llm.client import LLMClient
from memo.llm.speech import LocalTranscriber
from memo.tools import all_tools
from memo.tools.memory import Memory
from memo.tools.screen import screen_tool


def is_admin() -> bool:
    if sys.platform == "win32":
        import ctypes

        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    return os.geteuid() == 0


def build_llm(settings: Settings) -> LLMClient:
    """Connect to the online provider, or start the models on this computer."""
    transcriber = None
    base_url, api_key = settings.llm_base_url, settings.llm_api_key
    if settings.local:
        local = engine.start(settings.data_dir, settings.local_model, settings.local_gpu)
        base_url, api_key = f"{local.url}/v1/", local.api_key
        transcriber = LocalTranscriber(
            settings.stt_model, settings.stt_model_en, settings.stt_device
        )
        print("Loading the speech model (the first time downloads about 800 MB).")
        transcriber.load()
    elif not api_key:
        raise engine.EngineError("No API key. Set LLM_API_KEY in .env.")
    return LLMClient(
        base_url,
        api_key,
        settings.llm_model,
        transcribe_model=settings.transcribe_model,
        thinking=settings.thinking,
        transcriber=transcriber,
        timeout=300 if settings.local else 60,
    )


def build_assistant(settings: Settings, llm: LLMClient, emit) -> Assistant:
    memory = Memory(settings.data_dir / "memory.json")
    tools = all_tools()
    for tool in (screen_tool(llm), *memory.tools()):
        tools[tool.name] = tool
    audit = AuditLog(settings.data_dir / "audit.log")
    return Assistant(llm, tools, audit, emit, memory)


def main() -> None:
    if is_admin():
        sys.exit("Do not run MeMo as administrator/root.")
    logging.basicConfig(level=logging.WARNING)
    settings = load_settings()
    try:
        llm = build_llm(settings)
    except engine.EngineError as error:
        sys.exit(str(error))

    question: list[str] = []
    asked = threading.Event()

    def show(kind: str, data: dict) -> None:
        if kind == "confirm":
            question[:] = [data["id"]]
            print(f"Allow {data['tool']} {data['args']}? Say yes or no, or type y or n.")
            asked.set()
        elif kind == "confirm_closed":
            asked.clear()
        elif kind == "action":
            print(f"  > {data['tool']} {data['args']}")
        elif "text" in data:
            print(f"[{kind}] {data['text']}")

    assistant = build_assistant(settings, llm, show)
    microphone = Microphone(assistant.recording)
    try:
        microphone.start()
    except Exception as error:  # PortAudio raises its own types
        print(f"The microphone is not available ({error}). You can still type.")
    print("\nMeMo is listening. Speak, or type a command. Ctrl+C quits.\n")
    try:
        while True:
            text = input()
            if asked.is_set():
                assistant.answer(question[0], text.strip().lower() in ("y", "yes", "بله"))
            else:
                assistant.command(text)
    except (KeyboardInterrupt, EOFError):
        microphone.stop()


if __name__ == "__main__":
    main()
