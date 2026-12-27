"""Open applications, web pages, files and folders."""

import asyncio
import os
import re
import shutil
import subprocess
import webbrowser
from urllib.parse import urlsplit

from memo.settings import words
from memo.system import installed, windows
from memo.tools.base import Args, Risk, Tool, ToolError, obj
from memo.tools.files import resolve
from memo.tools.process import current_os

# Applications that open without confirmation. Anything else could be a destructive
# program (for example "poweroff"), so it is treated as high risk.
SAFE_APPS = {
    "windows": {"chrome", "firefox", "msedge", "brave", "opera", "notepad", "calc", "mspaint",
                "explorer", "winword", "excel", "powerpnt", "onenote", "outlook", "wordpad",
                "snippingtool", "magnify", "osk", "charmap", "spotify", "vlc"},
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
    name = words.app(name) or name
    return f"Opened {await asyncio.to_thread(_open, name)}."


# Opening one of these shows it. Anything else may be a program, so it asks first.
SHOWN = frozenset(
    ".txt .md .pdf .doc .docx .xls .xlsx .ppt .pptx .odt .ods .odp .csv .jpg .jpeg .png .gif "
    ".webp .bmp .mp3 .wav .ogg .flac .m4a .mp4 .mkv .avi .mov .webm".split()
)


def is_url(target: str) -> bool:
    parts = urlsplit(target)
    return parts.scheme in ("http", "https") and bool(parts.netloc)


def open_risk(args: Args) -> Risk:
    target = str(args.get("target", ""))
    if is_url(target):
        return Risk.LOW
    try:
        path = resolve(target)
    except (ToolError, OSError):
        return Risk.LOW  # it will be refused when run
    return Risk.LOW if path.is_dir() or path.suffix.lower() in SHOWN else Risk.HIGH


async def open_target(args: Args) -> str:
    target = args["target"].strip()
    if is_url(target):
        if not await asyncio.to_thread(webbrowser.open, target):
            raise ToolError("No web browser is available.")
        return f"Opened {target}."
    if "://" in target:
        raise ToolError("Only http and https addresses can be opened.")
    path = resolve(target)
    try:
        await asyncio.to_thread(windows.open_path, str(path))
    except OSError as error:
        raise ToolError("Could not open it.") from error
    return f"Opened {path}."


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
        "open",
        "Open a web page or web search (http/https address) in the browser, or a file or "
        "folder of the home folder with its own program.",
        obj(["target"], target={"type": "string"}),
        open_risk,
        open_target,
        parallel=True,
    ),
]
