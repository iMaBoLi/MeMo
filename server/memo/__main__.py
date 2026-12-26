"""Command line: run the server and manage paired devices."""

import argparse
import logging
import os
import sys

import uvicorn

from memo.api.app import create_app
from memo.api.auth import DeviceStore
from memo.config import load_settings
from memo.core.audit import AuditLog
from memo.llm.client import LLMClient
from memo.tools import all_tools


def is_admin() -> bool:
    if sys.platform == "win32":
        import ctypes

        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    return os.geteuid() == 0


def main() -> None:
    parser = argparse.ArgumentParser(prog="memo")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("serve", help="run the server")
    commands.add_parser("devices", help="list paired devices")
    for name, description in (("pair", "pair a phone"), ("revoke", "remove a phone")):
        commands.add_parser(name, help=description).add_argument("name")
    options = parser.parse_args()

    settings = load_settings()
    store = DeviceStore(settings.data_dir / "devices.json")

    if options.command == "pair":
        token = store.pair(options.name)
        print(f"Token for '{options.name}' (shown only once):\n\n{token}\n")
        print(f"Open on the phone: https://<your-computer-address>/#token={token}")
    elif options.command == "revoke":
        print("Revoked." if store.revoke(options.name) else "No such device.")
    elif options.command == "devices":
        print("\n".join(store.devices()) or "No paired devices.")
    else:
        if is_admin():
            sys.exit("Do not run MeMo as administrator/root.")
        if not settings.llm_api_key:
            sys.exit("Set LLM_API_KEY (your Gemini API key) in the .env file.")
        logging.basicConfig(level=logging.INFO)
        llm = LLMClient(settings.llm_base_url, settings.llm_api_key, settings.llm_model)
        app = create_app(store, llm, all_tools(), AuditLog(settings.data_dir / "audit.log"))
        uvicorn.run(app, host=settings.host, port=settings.port)


if __name__ == "__main__":
    main()
