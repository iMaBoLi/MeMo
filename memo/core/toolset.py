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
        r"فایل|پوشه|فولدر|سند|متن|دسکتاپ|دانلود|بنویس|بخوان|بخون|حذف|پاک|منتقل|تغییر نام|برگردان|"
        r"file|folder|document|desktop|download|write|read|delete|remove|move|rename|undo",
    ),
    (("run_command",), r"دستور|ترمینال|اجرا|نصب|command|terminal|run|powershell|install"),
    (("clipboard",), r"کلیپ|کپی|clipboard|copy|copied|paste"),
    (("memory",), r"یادت|به خاطر|فراموش|حافظه|remember|forget|memory"),
    (("note",), r"یادداشت|نوت|note"),
    (("task",), r"کارهام|کارهای|لیست کار|وظیفه|تسک|task|todo|to-do|to do"),
    (("save_screenshot",), r"اسکرین|عکس|screenshot|capture"),
    (("drag",), r"بکش|درگ|drag|slider"),
)
_EXTRA = {name for names, _ in EXTRAS for name in names}


def grow(active: list[str], text: str) -> None:
    """Add the tools this request calls for to the end of the list."""
    text = text.lower().replace("\u200c", " ")
    for names, pattern in EXTRAS:
        if re.search(pattern, text):
            active.extend(name for name in names if name not in active)


def ordered(available: Iterable[str], active: list[str]) -> list[str]:
    """The tools to send: the core, then what was added, then any that are not sorted."""
    names = list(available)
    known = [name for name in (*CORE, *active) if name in names]
    return known + [name for name in names if name not in CORE and name not in _EXTRA]
