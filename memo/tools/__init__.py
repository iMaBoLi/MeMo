"""The registry of everything the assistant can do."""

from memo.tools import apps, clipboard, command, control, desktop, files, system, windows
from memo.tools.base import Tool


def all_tools() -> dict[str, Tool]:
    modules = (apps, system, files, desktop, command, control, windows, clipboard)
    return {tool.name: tool for module in modules for tool in module.TOOLS}
