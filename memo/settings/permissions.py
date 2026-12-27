"""Which kinds of action the user lets MeMo do.

Each group can be off, ask every time, normal (the tool's own risk level
decides), or always: run without asking. Only the user can choose "always";
nothing widens it on their behalf.
"""

from dataclasses import dataclass, replace

from memo.settings import config
from memo.tools.base import Args, Risk, Tool

# From the widest to the strictest.
LEVELS = ("always", "normal", "ask", "off")


@dataclass(frozen=True)
class Group:
    id: str
    title: str
    description: str
    tools: tuple[str, ...]


GROUPS = (
    Group(
        "apps",
        "Programs and computer",
        "Open programs, pages and files, windows, sound, brightness, lock and power",
        ("open_app", "open", "manage_window", "media", "system"),
    ),
    Group(
        "screen",
        "Screen, mouse and keyboard",
        "See the screen, click, type and use the clipboard",
        ("look_at_screen", "click", "click_text", "drag", "scroll", "wait", "type_text",
         "press_keys", "save_screenshot", "clipboard"),
    ),
    Group("read", "Read files", "Find files and read them",
          ("list_folder", "read_file", "find_files")),
    Group("write", "Change files", "Create, replace, move, rename, trash",
          ("write_file", "change_file")),
    Group("command", "Run programs", "Any command, with arguments", ("run_command",)),
    Group("personal", "Memory and lists", "Memory, reminders, notes and to-do list",
          ("memory", "reminder", "note", "task")),
)
# The groups of version 1 that each group replaces.
_BEFORE = {
    "apps": ("apps", "web", "info", "sound", "lock", "power", "display", "windows", "open"),
    "screen": ("control", "keyboard", "screen", "clipboard"),
    "read": ("read", "find"),
    "personal": ("memory", "reminders", "notes", "tasks"),
}
_BY_TOOL = {tool: group.id for group in GROUPS for tool in group.tools}


def key(group: str) -> str:
    return f"ALLOW_{group.upper()}"


def load() -> dict[str, str]:
    saved = config.read_saved()
    levels = {}
    for group in GROUPS:
        if key(group.id) in saved:
            found = [saved[key(group.id)]]
        else:  # an old choice that was stricter than normal still counts
            old = (saved.get(key(name)) for name in _BEFORE.get(group.id, ()))
            found = [value for value in old if value in ("ask", "off")]
        # A damaged value must not widen access.
        values = [value if value in LEVELS else "off" for value in found]
        levels[group.id] = max(values, key=LEVELS.index, default="normal")
    return levels


def title_of(tool: str) -> str:
    """The name of the permission a tool needs, as shown on the Access page."""
    return next((group.title for group in GROUPS if tool in group.tools), "")


def level_of(levels: dict[str, str], tool: str) -> str:
    group = _BY_TOOL.get(tool)
    # A tool that belongs to no group is a mistake in the code: keep it off.
    return levels.get(group, "normal") if group else "off"


def apply(tools: dict[str, Tool], levels: dict[str, str]) -> dict[str, Tool]:
    """The tools that are allowed: "ask" raises their risk, "always" lowers it."""
    allowed = {}
    for name, tool in tools.items():
        level = level_of(levels, name)
        if level == "off":
            continue
        if level == "ask":

            def risk(args: Args, tool: Tool = tool) -> Risk:
                return max(Risk.MEDIUM, tool.risk_for(args))

            tool = replace(tool, risk=risk)
        elif level == "always":
            tool = replace(tool, risk=Risk.LOW)
        allowed[name] = tool
    return allowed
