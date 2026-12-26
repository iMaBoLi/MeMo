"""Command line: run the server and manage paired devices."""

import argparse
import logging
import os
import sys
import threading

import uvicorn

from memo.api.app import create_app
from memo.api.auth import DeviceStore
from memo.config import Settings, load_settings
from memo.core.audit import AuditLog
from memo.llm import engine
from memo.llm.client import LLMClient
from memo.llm.speech import LocalTranscriber
from memo.network import ensure_certificate, lan_addresses
from memo.setup import ask_api_keys, pair, run_setup
from memo.tools import all_tools
from memo.tools.memory import Memory
from memo.tools.screen import screen_tool


def is_admin() -> bool:
    if sys.platform == "win32":
        import ctypes

        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    return os.geteuid() == 0


def main() -> None:
    parser = argparse.ArgumentParser(prog="memo")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("start", help="set up if needed, then run the server")
    commands.add_parser("setup", help="prepare the AI models and pair a phone")
    commands.add_parser("serve", help="run the server")
    commands.add_parser("keys", help="add Gemini API keys (online mode)")
    commands.add_parser("devices", help="list paired devices")
    for name, description in (("pair", "pair a phone"), ("revoke", "remove a phone")):
        commands.add_parser(name, help=description).add_argument("name")
    options = parser.parse_args()

    if options.command in ("start", "setup", "serve") and is_admin():
        sys.exit("Do not run MeMo as administrator/root.")
    store = DeviceStore(load_settings().data_dir / "devices.json")

    if options.command in ("start", "setup"):
        run_setup(store)
    settings = load_settings()  # setup may have changed .env

    if options.command == "keys":
        if settings.local:
            sys.exit("The local models need no key. For Gemini, set MEMO_AI=gemini in .env.")
        ask_api_keys(settings)
    elif options.command == "pair":
        pair(settings, store, options.name)
    elif options.command == "revoke":
        print("Revoked." if store.revoke(options.name) else "No such device.")
    elif options.command == "devices":
        print("\n".join(store.devices()) or "No paired devices.")
    elif options.command in ("start", "serve"):
        serve(settings, store)


def warm_up(transcriber: LocalTranscriber) -> None:
    """Load the speech model in the background so the first sentence is not slow."""
    try:
        transcriber.load()
    except Exception:
        logging.exception("Could not load the speech model")


def serve(settings: Settings, store: DeviceStore) -> None:
    transcriber = None
    base_url, api_key = settings.llm_base_url, settings.llm_api_key
    if settings.local:
        try:
            local = engine.start(settings.data_dir, settings.local_model, settings.local_gpu)
        except engine.EngineError as error:
            sys.exit(str(error))
        base_url, api_key = f"{local.url}/v1/", local.api_key
        transcriber = LocalTranscriber(
            settings.stt_model, settings.stt_model_en, settings.stt_device
        )
        threading.Thread(target=warm_up, args=(transcriber,), daemon=True).start()
    elif not settings.llm_api_key:
        sys.exit("No API key. Run: uv run memo setup")
    logging.basicConfig(level=logging.INFO)
    llm = LLMClient(
        base_url,
        api_key,
        settings.llm_model,
        transcribe_model=settings.transcribe_model,
        thinking=settings.thinking,
        transcriber=transcriber,
        timeout=300 if settings.local else 60,
    )
    memory = Memory(settings.data_dir / "memory.json")
    tools = all_tools()
    for tool in (screen_tool(llm), *memory.tools()):
        tools[tool.name] = tool
    audit = AuditLog(settings.data_dir / "audit.log")
    app = create_app(store, llm, tools, audit, memory)
    certificate, key = ensure_certificate(settings.data_dir, lan_addresses())
    print("\n  MeMo is running. Keep this window open. Press Ctrl+C to stop.\n")
    uvicorn.run(
        app,
        host=settings.host,
        port=settings.port,
        ssl_certfile=str(certificate),
        ssl_keyfile=str(key),
        log_level="warning",
    )


if __name__ == "__main__":
    main()
