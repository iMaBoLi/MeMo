"""The registry of everything the assistant can do."""

from memo.tools import apps, command, desktop, files, system
from memo.tools.base import Tool


def all_tools() -> dict[str, Tool]:
    modules = (apps, system, files, desktop, command)
    return {tool.name: tool for module in modules for tool in module.TOOLS}
