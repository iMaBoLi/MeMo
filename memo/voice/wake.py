"""Decide whether a spoken sentence is addressed to the assistant by name."""

import re
from difflib import SequenceMatcher

DEFAULT_NAMES = "ممو, میمو, MeMo"
FILLERS = {"هی", "سلام", "خب", "اهای", "آهای", "الو", "hey", "hi", "ok", "okay", "hello"}
MAX_LEADING_WORDS = 3  # the name must be near the start, or be the very last word
SIMILARITY = 0.8  # speech recognition often spells the name slightly differently

_WORD = re.compile(r"[^\s.,!?;:\"'«»()\-؟،؛]+")
_LETTERS = str.maketrans({"ي": "ی", "ك": "ک", "\u200c": None})
_MARKS = re.compile("[\u064b-\u065f\u0670]")


def normalize(word: str) -> str:
    return _MARKS.sub("", word.lower().translate(_LETTERS))


def split_names(text: str) -> list[str]:
    """Names separated by commas."""
    names = (normalize(name).replace(" ", "") for name in re.split("[,،]", text))
    return [name for name in names if name]


def _is_name(candidate: str, names: list[str]) -> bool:
    return any(
        candidate == name
        or (len(name) >= 3 and SequenceMatcher(None, candidate, name).ratio() > SIMILARITY)
        for name in names
    )


def might_call(text: str, names: list[str]) -> bool:
    """Whether a rough transcript could contain the name. It errs towards yes."""
    words = [normalize(match.group()) for match in _WORD.finditer(text)]
    near = [*words[:MAX_LEADING_WORDS + 1], *words[-2:]]
    joined = ["".join(words[i : i + 2]) for i in range(MAX_LEADING_WORDS)]
    return any(
        SequenceMatcher(None, candidate, name).ratio() >= 0.5
        for candidate in (*near, *joined)
        for name in names
    )


def command_after_name(text: str, names: list[str]) -> str | None:
    """The request in a sentence that calls the name.

    None when the name was not called, and "" when only the name was said.
    """
    matches = list(_WORD.finditer(text))
    words = [normalize(match.group()) for match in matches]
    # (first word of the name, number of words): the name may be heard as two words.
    places = [(start, size) for start in range(MAX_LEADING_WORDS) for size in (1, 2)]
    places.append((len(words) - 1, 1))
    for start, size in places:
        if start < 0 or start + size > len(words):
            continue
        if not _is_name("".join(words[start : start + size]), names):
            continue
        after = text[matches[start + size - 1].end() :].strip(" .,!?؟،؛:")
        if after:
            return after
        if all(word in FILLERS for word in words[:start]):
            return ""
        return text[: matches[start].start()].strip(" .,!?؟،؛:")
    return None
