"""The window's texts in each of its languages, read from memo/ui/<language>.json."""

import json
from pathlib import Path

UI = Path(__file__).resolve().parent.parent / "ui"
RIGHT_TO_LEFT = ("fa",)


def strings(language: str) -> dict:
    """What the page needs to show one language. Unknown ones are shown in English."""
    if language not in ("en", "fa"):
        language = "en"
    table = json.loads((UI / f"{language}.json").read_text(encoding="utf-8"))
    return {"rtl": language in RIGHT_TO_LEFT, "strings": table}
