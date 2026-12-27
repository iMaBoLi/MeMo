"""Open applications and web pages."""

import asyncio
import os
import re
import shutil
import subprocess
import webbrowser
from urllib.parse import urlsplit

from memo.system import installed
from memo.tools.base import Args, Risk, Tool, ToolError, obj
from memo.tools.process import current_os

# Applications that open without confirmation. Anything else could be a destructive
# program (for example "poweroff"), so it is treated as high risk.
SAFE_APPS = {
    "windows": {"chrome", "firefox", "msedge", "notepad", "calc", "mspaint", "explorer"},
    "linux": {"firefox", "google-chrome", "chromium", "gedit", "gnome-calculator", "nautilus"},
}
_APP_NAME = re.compile(r"[\w][\w .+-]{0,63}")


def app_risk(args: Args) -> Risk:
    return Risk.LOW if args["name"].lower() in SAFE_APPS[current_os()] else Risk.HIGH


def _run_program(name: str) -> bool:
    """Start a program known to the system by this name."""
    if current_os() == "windows":
        try:
            os.startfile(name)  # type: ignore[attr-defined]
        except OSError:
            return False
        return True
    if (path := shutil.which(name)) is None:
        return False
    subprocess.Popen(
        [path],
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        start_new_session=True,
    )
    return True


def _open(name: str) -> str:
    # A safe name means exactly that program, not one in the menu that sounds like it.
    if name.lower() in SAFE_APPS[current_os()] and _run_program(name):
        return name
    if app := installed.find(name):
        try:
            installed.launch(app)
        except (OSError, ValueError) as error:
            raise ToolError(f"Could not start {app['name']}.") from error
        return app["name"]
    if _run_program(name):
        return name
    raise ToolError(f"Application '{name}' was not found.")


async def open_app(args: Args) -> str:
    name = args["name"]
    if not _APP_NAME.fullmatch(name):
        raise ToolError("Give an application name, not a path or a command line.")
    return f"Opened {await asyncio.to_thread(_open, name)}."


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
        "Open an installed application by its name.",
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
