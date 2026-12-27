"""The window's files agree with each other and with the program."""

import json
import re
from pathlib import Path

from memo.ai.models import CATALOG
from memo.commands.library import ENTRIES
from memo.settings import permissions, preferences

UI = Path(__file__).resolve().parent.parent / "memo" / "ui"
PAGE = (UI / "index.html").read_text(encoding="utf-8")
SCRIPT = (UI / "app.js").read_text(encoding="utf-8")
TABLE = json.loads((UI / "fa.json").read_text(encoding="utf-8"))


def test_every_element_the_script_asks_for_exists():
    wanted = set(re.findall(r'\$\("([\w-]+)"\)', SCRIPT))
    present = set(re.findall(r'\bid="([\w-]+)"', PAGE))
    assert wanted <= present, wanted - present


def test_every_control_is_a_known_preference():
    assert set(re.findall(r'data-pref="(\w+)"', PAGE)) <= set(preferences.PREFERENCES)


def test_backend_words_have_persian():
    wanted = [model.note for model in CATALOG.values() if not model.custom]
    wanted += [text for group in permissions.GROUPS for text in (group.title, group.description)]
    wanted += [tool.replace("_", " ") for group in permissions.GROUPS for tool in group.tools]
    wanted += [text for entry in ENTRIES for text in (entry.title, entry.group)]
    assert [text for text in wanted if text not in TABLE] == []


def test_script_phrases_have_persian():
    joined = re.sub(r'"\s*\+\s*"', "", SCRIPT)  # long phrases are split over lines
    wanted = re.findall(r'\bt\("((?:[^"\\]|\\.)+)"', joined)
    assert [text for text in wanted if text not in TABLE] == []


def test_translations_keep_their_blanks():
    for english, persian in TABLE.items():
        assert sorted(re.findall(r"\{\w+\}", english)) == sorted(re.findall(r"\{\w+\}", persian))


def test_both_languages_have_the_same_keys():
    english = json.loads((UI / "en.json").read_text(encoding="utf-8"))
    assert english == {key: key for key in TABLE}
