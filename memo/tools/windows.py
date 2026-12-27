"""Work with the open windows, and open files and folders."""

import asyncio
from pathlib import Path

from memo.system import windows
from memo.tools.base import Args, Risk, Tool, ToolError, obj
from memo.tools.files import resolve

ACTIONS = ["focus", "minimize", "maximize", "restore", "close"]
# Opening one of these shows it. Anything else may be a program, so it asks first.
SHOWN = frozenset(
    ".txt .md .pdf .doc .docx .xls .xlsx .ppt .pptx .odt .ods .odp .csv .jpg .jpeg .png .gif "
    ".webp .bmp .mp3 .wav .ogg .flac .m4a .mp4 .mkv .avi .mov .webm".split()
)


def _find(name: str) -> dict:
    wanted = name.strip().lower()
    found = windows.listed()
    for key in ("title", "program"):
        for one in found:
            if wanted and wanted in str(one.get(key, "")).lower():
                return one
    open_now = ", ".join(one["title"] for one in found[:20]) or "none"
    raise ToolError(f"No window matches that. Open windows: {open_now}")


async def manage_window(args: Args) -> str:
    def act() -> str:
        window = _find(args["name"])
        windows.change(window["id"], args["action"])
        return window["title"]

    try:
        title = await asyncio.to_thread(act)
    except OSError as error:
        raise ToolError("Could not change that window.") from error
    return f"{args['action'].capitalize()}: {title}"


def window_risk(args: Args) -> Risk:
    return Risk.MEDIUM if args.get("action") == "close" else Risk.LOW


def open_risk(args: Args) -> Risk:
    try:
        path = resolve(args.get("path", ""))
    except (ToolError, OSError):
        return Risk.LOW  # it will be refused when run
    return Risk.LOW if path.is_dir() or path.suffix.lower() in SHOWN else Risk.HIGH


async def open_path(args: Args) -> str:
    path: Path = resolve(args["path"])
    try:
        await asyncio.to_thread(windows.open_path, str(path))
    except OSError as error:
        raise ToolError("Could not open it.") from error
    return f"Opened {path}."


TOOLS = [
    Tool(
        "manage_window",
        "Switch to, minimize, maximize, restore or close an open window. "
        "name is part of its title or of the program's name.",
        obj(
            ["name", "action"],
            name={"type": "string"},
            action={"type": "string", "enum": ACTIONS},
        ),
        window_risk,
        manage_window,
    ),
    Tool(
        "open_path",
        "Open a file or folder of the home folder with its own program.",
        obj(["path"], path={"type": "string"}),
        open_risk,
        open_path,
    ),
]
