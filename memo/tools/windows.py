"""Work with the open windows."""

import asyncio

from memo.system import windows
from memo.tools.base import Args, Risk, Tool, ToolError, obj

ACTIONS = ["focus", "minimize", "maximize", "restore", "close"]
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
]
