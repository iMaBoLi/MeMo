"""Open applications and web pages."""

import asyncio
import os
import re
import shutil
import subprocess
import webbrowser
from urllib.parse import urlsplit

from memo.tools.base import Args, Risk, Tool, ToolError, obj
from memo.tools.process import current_os, run_process

# Applications that open without confirmation. Anything else could be a destructive
# program (for example "poweroff"), so it is treated as high risk.
SAFE_APPS = {
    "windows": {"chrome", "firefox", "msedge", "notepad", "calc", "mspaint", "explorer"},
    "linux": {"firefox", "google-chrome", "chromium", "gedit", "gnome-calculator", "nautilus"},
    "macos": {"safari", "google chrome", "firefox", "calculator", "textedit", "notes", "finder"},
}
_APP_NAME = re.compile(r"[\w][\w .+-]{0,63}")


def app_risk(args: Args) -> Risk:
    return Risk.LOW if args["name"].lower() in SAFE_APPS[current_os()] else Risk.HIGH


async def open_app(args: Args) -> str:
    name = args["name"]
    if not _APP_NAME.fullmatch(name):
        raise ToolError("Give an application name, not a path or a command line.")
    system = current_os()
    if system == "macos":
        await run_process(["open", "-a", name])
    elif system == "windows":
        try:
            await asyncio.to_thread(os.startfile, name)  # type: ignore[attr-defined]
        except OSError as error:
            raise ToolError(f"Application '{name}' was not found.") from error
    else:
        path = shutil.which(name)
        if path is None:
            raise ToolError(f"Application '{name}' was not found.")
        subprocess.Popen(  # noqa: ASYNC220 - returns immediately; the app keeps running
            [path],
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            start_new_session=True,
        )
    return f"Opened {name}."


async def open_url(args: Args) -> str:
    url = args["url"]
    parts = urlsplit(url)
    if parts.scheme not in ("http", "https") or not parts.netloc:
        raise ToolError("Only http and https addresses can be opened.")
    if not await asyncio.to_thread(webbrowser.open, url):
        raise ToolError("No web browser is available.")
    return f"Opened {url}."


TOOLS = [
    Tool(
        "open_app",
        "Open an application on the computer by its executable or application name.",
        obj(["name"], name={"type": "string"}),
        app_risk,
        open_app,
        parallel=True,
    ),
    Tool(
        "open_url",
        "Open a web page or web search in the default browser.",
        obj(["url"], url={"type": "string"}),
        Risk.LOW,
        open_url,
        parallel=True,
    ),
]
