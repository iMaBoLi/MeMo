"""Helpers the studios share: the files they may read and write, and model answers."""

import json
import re
import shutil
import subprocess
from pathlib import Path

from memo.features.base import FeatureError
from memo.tools import files

MAX_INPUT = 50_000_000


# Arabic and Persian spellings of one letter, and the digits of both, compare as equal.
_SAME = str.maketrans("يكىةۀأإآ۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩", "یکیههااا01234567890123456789")


def normalize(text: str) -> str:
    return text.translate(_SAME).replace("\u200c", " ").replace("ـ", "").lower()


def source(value, kinds: tuple[str, ...] = ()) -> Path:
    """An existing file the file tools may read."""
    if not str(value or "").strip():
        raise FeatureError("Choose a file first.")
    path = files.resolve(str(value).strip())
    if not path.is_file():
        raise FeatureError("That file does not exist.")
    if path.stat().st_size > MAX_INPUT:
        raise FeatureError("That file is too large.")
    if kinds and path.suffix.lower() not in kinds:
        raise FeatureError(f"This kind of file is needed: {', '.join(kinds)}")
    return path


def folder(value) -> Path:
    """An existing folder the file tools may look into."""
    if not str(value or "").strip():
        raise FeatureError("Choose a folder first.")
    path = files.resolve(str(value).strip())
    if not path.is_dir():
        raise FeatureError("That folder does not exist.")
    return path


def fresh(path: Path) -> Path:
    """path, or "name (2).ext" when it exists: results never replace the user's files."""
    found, number = path, 2
    while found.exists():
        found = path.with_name(f"{path.stem} ({number}){path.suffix}")
        number += 1
    return found


def target(value, default: Path) -> Path:
    """Where to write a result: what the user typed, else beside the source; never over a file."""
    path = files.resolve(str(value).strip()) if str(value or "").strip() else default
    path = files.resolve(str(path))
    path.parent.mkdir(parents=True, exist_ok=True)
    return fresh(path)


def program(name: str, why: str = "") -> str:
    """The path of an optional program, or a message saying what is missing."""
    found = shutil.which(name)
    if not found:
        raise FeatureError(why or f"This needs the program {name}, which is not installed.")
    return found


def run(argv: list[str], seconds: float = 120, cwd: Path | None = None,
        data: str | None = None) -> tuple[int, str]:
    """A program without a shell: (exit code, output)."""
    try:
        done = subprocess.run(
            argv, cwd=cwd, input=data, capture_output=True, text=True, errors="replace",
            timeout=seconds, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            **({} if data is not None else {"stdin": subprocess.DEVNULL}),
        )
    except subprocess.TimeoutExpired as error:
        raise FeatureError("It took too long and was stopped.") from error
    except OSError as error:
        raise FeatureError(f"Could not start {Path(argv[0]).name}: {error.strerror}") from error
    return done.returncode, (done.stdout + done.stderr).strip()



def size(count: float) -> str:
    for unit in ("B", "KB", "MB", "GB"):
        if count < 1024 or unit == "GB":
            return f"{count:.0f} {unit}" if unit == "B" else f"{count:.1f} {unit}"
        count /= 1024
    return ""


def json_in(reply: str, kind: type = list):
    """The first JSON value of the wanted type in a model's answer, else None."""
    pattern = r"\[.*\]" if kind is list else r"\{.*\}"
    if found := re.search(pattern, reply, re.DOTALL):
        try:
            value = json.loads(found[0])
        except ValueError:
            return None
        if isinstance(value, kind):
            return value
    return None


def unfenced(reply: str) -> str:
    """A model answer without the ``` around it."""
    found = re.search(r"```[\w-]*\n(.*?)```", reply, re.DOTALL)
    return (found[1] if found else reply).strip()
