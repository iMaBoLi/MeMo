"""The user's own commands: one sentence that opens several things.

They are listed in config/commands.json, for example:

    [{"say": ["work mode", "حالت کار"], "open": ["notepad", "https://mail.google.com"]}]
"""

import json
import logging
from pathlib import Path

from memo.commands import instant
from memo.tools.base import Args

log = logging.getLogger(__name__)

EXAMPLE = [{"say": ["حالت کار", "work mode"], "open": ["https://mail.google.com", "notepad"]}]


def create(path: Path) -> None:
    if not path.is_file():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(EXAMPLE, ensure_ascii=False, indent=2), encoding="utf-8")


def sentences(path: Path) -> list[str]:
    """The first sentence of each of the user's commands."""
    if not path.is_file():
        return []
    try:
        found = json.loads(path.read_text(encoding="utf-8-sig"))
        return [str(command["say"][0]) for command in found]
    except (OSError, ValueError, KeyError, TypeError, IndexError):
        log.warning("Could not read %s", path, exc_info=True)
        return []


def steps(path: Path, sentence: str) -> list[tuple[str, Args]]:
    """What the sentence asks to open, or nothing when it is not one of the commands."""
    if not path.is_file():
        return []
    wanted = instant.clean(sentence)
    try:
        for command in json.loads(path.read_text(encoding="utf-8-sig")):
            if wanted in [instant.clean(phrase) for phrase in command["say"]]:
                return [
                    ("open_url", {"url": target})
                    if target.startswith(("http://", "https://"))
                    else ("open_app", {"name": target})
                    for target in command["open"]
                ]
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        log.warning("Could not read %s", path, exc_info=True)
    return []
