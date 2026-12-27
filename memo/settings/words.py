"""Words the user can teach MeMo, in config/words.json:

"apps" maps what you call a program to its name on the computer.
"fix" maps what speech recognition writes wrongly to what you said.
"""

import json
import logging
import re
from pathlib import Path

from memo.core.text import normalize
from memo.settings import config

log = logging.getLogger(__name__)

DEFAULT = {
    "apps": {
        "کروم": "chrome",
        "گوگل کروم": "chrome",
        "فایرفاکس": "firefox",
        "تلگرام": "telegram",
        "واتساپ": "whatsapp",
        "ماشین حساب": "calculator",
        "نوت پد": "notepad",
        "ورد": "word",
        "اکسل": "excel",
        "پاورپوینت": "powerpoint",
        "وی اس کد": "visual studio code",
        "اسپاتیفای": "spotify",
    },
    "fix": {"تلگرامو": "تلگرام رو", "کرومو": "کروم رو"},
}
_read: tuple[tuple, dict] = ((), DEFAULT)


def path() -> Path:
    return config.data_folder() / "config" / "words.json"


def create() -> Path:
    target = path()
    if not target.is_file():
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(json.dumps(DEFAULT, ensure_ascii=False, indent=2), encoding="utf-8")
    return target


def load() -> dict:
    """The user's file, or the built-in words when there is none or it is damaged."""
    global _read
    target = path()
    try:
        found = target.stat()
        stamp = (target, found.st_mtime_ns, found.st_size)
        if _read[0] != stamp:
            saved = json.loads(target.read_text(encoding="utf-8-sig"))
            words = {
                part: {str(k): str(v) for k, v in saved.get(part, {}).items() if k and v}
                for part in ("apps", "fix")
            }
            _read = (stamp, words)
    except FileNotFoundError:
        return DEFAULT
    except (OSError, ValueError, AttributeError):
        log.warning("Could not read %s", target, exc_info=True)
        return DEFAULT
    return _read[1]


def app(spoken: str) -> str | None:
    """The program the user means by this name, if they gave it one."""
    wanted = normalize(spoken).strip()
    return next(
        (program for name, program in load()["apps"].items() if normalize(name) == wanted), None
    )


def correct(text: str) -> str:
    """Put right the mistakes speech recognition is known to make."""
    for wrong, right in load()["fix"].items():
        text = re.sub(rf"(?<!\w){re.escape(wrong)}(?!\w)", lambda _: right, text)
    return text
