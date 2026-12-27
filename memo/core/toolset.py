"""Which tools the model is told about.

Every tool in a request is text the model has to read, so only the everyday ones are
always sent. The others join when a request mentions what they are for. The list only
grows during a conversation and keeps its order, so the model's cache stays useful.
"""

import re
from collections.abc import Iterable

CORE = (
    "open_app", "open", "manage_window", "media", "system", "find_files", "reminder",
    "look_at_screen", "click", "click_text", "type_text", "press_keys", "scroll", "wait",
)
# tools that are only sent when the request has one of these words
EXTRAS: tuple[tuple[tuple[str, ...], str], ...] = (
    (
        ("list_folder", "read_file", "write_file", "change_file"),
        r"file|folder|document|desktop|download|write|read|delete|remove|move|rename|undo",
    ),
    (("run_command",), r"command|terminal|run|powershell|install"),
    (("clipboard",), r"clipboard|copy|copied|paste"),
    (("memory",), r"remember|forget|memory"),
    (("note",), r"note"),
    (("task",), r"task|todo|to-do|to do"),
    (("save_screenshot",), r"screenshot|capture"),
    (("drag",), r"drag|slider"),
)
_EXTRA = {name for names, _ in EXTRAS for name in names}


def grow(active: list[str], text: str) -> None:
    """Add the tools this request calls for to the end of the list."""
    text = text.lower()
    for names, pattern in EXTRAS:
        if re.search(pattern, text):
            active.extend(name for name in names if name not in active)


def ordered(available: Iterable[str], active: list[str]) -> list[str]:
    """The tools to send: the core, then what was added, then any that are not sorted."""
    names = list(available)
    known = [name for name in (*CORE, *active) if name in names]
    return known + [name for name in names if name not in CORE and name not in _EXTRA]
