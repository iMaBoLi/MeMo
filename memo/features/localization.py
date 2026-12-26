"""Localization studio: see what is not translated, correct it, and add whole languages.

The window's English text is the key. Persian is built in; a language file in the data
folder adds a language or corrects one, without touching the program's code.
"""

import json
import re
from functools import lru_cache
from pathlib import Path

from memo.features.base import (
    Feature,
    FeatureError,
    button,
    buttons,
    field,
    form,
    item,
    items,
    note,
    table,
)
from memo.features.common import source, target

UI = Path(__file__).resolve().parent.parent / "ui" / "i18n.js"
CODE = re.compile(r"[a-z]{2,3}(-[A-Z]{2})?")
RTL = ("fa", "ar", "he", "ur", "ps", "ckb")
_BLANK = re.compile(r"\{(\w+)\}")
BATCH = 15
SEPARATOR = " | "


@lru_cache
def builtin() -> dict[str, str]:
    """The Persian table that comes with the window; its keys are every known string."""
    words = UI.read_text(encoding="utf-8")
    body = words.split("const PERSIAN = {", 1)[1].split("\n};", 1)[0].strip().rstrip(",")
    return json.loads("{" + body + "}")


def folder(data_dir: Path) -> Path:
    return data_dir / "data" / "lang"


def load(data_dir: Path, code: str) -> dict:
    """{"name", "rtl", "strings"} of a language: the built-in one with the user's on top."""
    found = {"name": {"en": "English", "fa": "فارسی"}.get(code, code), "rtl": code in RTL,
             "strings": {}}
    if not CODE.fullmatch(code) or code == "en":
        return found
    if code == "fa":
        found["strings"] = dict(builtin())
    try:
        saved = json.loads((folder(data_dir) / f"{code}.json").read_text("utf-8-sig"))
        found["name"] = str(saved.get("name") or found["name"])[:40]
        found["rtl"] = bool(saved.get("rtl", found["rtl"]))
        found["strings"].update({str(k): v for k, v in saved.get("strings", {}).items()
                                 if isinstance(v, str) and v})
    except (OSError, ValueError, AttributeError):
        pass
    return found


def languages(data_dir: Path) -> list[dict]:
    codes = ["en", "fa"]
    if folder(data_dir).is_dir():
        codes += sorted(p.stem for p in folder(data_dir).glob("*.json")
                        if CODE.fullmatch(p.stem) and p.stem not in codes)
    return [{"code": c, "name": load(data_dir, c)["name"], "rtl": load(data_dir, c)["rtl"]}
            for c in codes]


def check(strings: dict[str, str]) -> tuple[list[str], list[str]]:
    """(missing keys, keys whose {blanks} differ)."""
    missing = [key for key in builtin() if not strings.get(key)]
    broken = [key for key, value in strings.items()
              if key in builtin() and sorted(_BLANK.findall(key)) != sorted(_BLANK.findall(value))]
    return missing, broken


class Localization(Feature):
    id = "localization"
    title = "Localization studio"
    summary = "Translate the window, correct words and add languages"
    group = "System"

    def __init__(self, hub) -> None:
        super().__init__(hub)
        self.code = "fa"
        self.words = ""

    def read(self) -> dict:
        return load(self.hub.data_dir, self.code)

    def save(self, changes: dict[str, str], name: str = "", rtl: bool | None = None) -> None:
        path = folder(self.hub.data_dir) / f"{self.code}.json"
        try:
            saved = json.loads(path.read_text("utf-8-sig"))
        except (OSError, ValueError):
            saved = {}
        current = self.read()
        strings = {**saved.get("strings", {}), **changes}
        saved = {"name": name or saved.get("name") or current["name"],
                 "rtl": current["rtl"] if rtl is None else rtl,
                 "strings": {k: v for k, v in strings.items() if v}}
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(saved, ensure_ascii=False, indent=1), "utf-8")

    def page(self):
        found = languages(self.hub.data_dir)
        codes = [one["code"] for one in found if one["code"] != "en"]
        current = self.read()
        missing, broken = check(current["strings"])
        blocks = [
            form("open", "Open", field("code", "Language", "select", self.code, codes)),
            table(["", ""], [[current["name"], "RTL" if current["rtl"] else "LTR"],
                             ["✓", len(builtin()) - len(missing)], ["✗", len(missing)],
                             ["{ }", len(broken)]]),
            buttons(button("Use this language", "use", code=self.code),
                    button("Use English", "use", code="en")),
        ]
        if missing or broken:
            lines = "\n".join(f"{key}{SEPARATOR}{current['strings'].get(key, '')}"
                              for key in [*broken, *missing][:BATCH])
            blocks.append(form("translate", "Save", field(
                "lines", "Missing words: write the translation after the |", "textarea", lines)))
        blocks.append(form("search", "Search", field("words", "Word or sentence", "text",
                                                     self.words)))
        if self.words:
            wanted = self.words.lower()
            hits = [(k, current["strings"].get(k, "")) for k in builtin()
                    if wanted in k.lower() or wanted in current["strings"].get(k, "").lower()]
            blocks += [items([item(k, v) for k, v in hits[:20]], "Nothing found.")]
            if hits:
                lines = "\n".join(f"{k}{SEPARATOR}{v}" for k, v in hits[:BATCH])
                blocks.append(form("translate", "Save", field(
                    "lines", "Correct the translation", "textarea", lines)))
        blocks += [
            form("add", "Add language",
                 field("code", "Language code (like de or ar)", "text"),
                 field("name", "Name of the language", "text"),
                 field("rtl", "Written right to left", "check", False)),
            form("export", "Export", field("path", "File name", "text",
                                           f"memo-{self.code}.json")),
            form("import", "Import", field("path", "Translation file", "file")),
            note("A translation file is JSON: the name, the direction and the words."),
        ]
        return blocks

    def act_open(self, args):
        code = str(args.get("code", ""))
        if not CODE.fullmatch(code) or code == "en":
            raise FeatureError("Choose a language.")
        self.code, self.words = code, ""

    def act_search(self, args):
        self.words = str(args.get("words", "")).strip()

    def act_translate(self, args):
        changes = {}
        for line in str(args.get("lines", "")).splitlines():
            key, mark, value = line.rpartition(SEPARATOR.strip())
            key, value = key.strip(), value.strip()
            if mark and key in builtin() and value:
                if sorted(_BLANK.findall(key)) != sorted(_BLANK.findall(value)):
                    raise FeatureError("Keep the words in {braces} unchanged.")
                changes[key] = value
        if not changes:
            raise FeatureError("Write a translation after the | first.")
        self.save(changes)
        return {"language": True, "message": "Saved."}

    def act_use(self, args):
        code = str(args.get("code", "en"))
        self.hub.controller.set_preference("UI_LANGUAGE", code)
        return {"language": code}

    def act_add(self, args):
        code, name = str(args.get("code", "")).strip(), str(args.get("name", "")).strip()[:40]
        if not CODE.fullmatch(code) or code == "en" or not name:
            raise FeatureError("Give a two-letter code and a name.")
        self.code = code
        self.save({}, name, bool(args.get("rtl")))
        return {"language": True, "message": "Saved."}

    def act_export(self, args):
        current = self.read()
        path = target(args.get("path"), Path.home() / f"memo-{self.code}.json")
        path.write_text(json.dumps(current, ensure_ascii=False, indent=1), "utf-8")
        return {"message": "Saved.", "output": str(path)}

    def act_import(self, args):
        try:
            data = json.loads(source(args.get("path"), (".json",)).read_text("utf-8-sig"))
            strings = {k: v for k, v in data["strings"].items()
                       if k in builtin() and isinstance(v, str)}
        except (ValueError, KeyError, TypeError, AttributeError) as error:
            raise FeatureError("That is not a translation file.") from error
        _, broken = check(strings)
        for key in broken:
            del strings[key]
        self.save(strings, str(data.get("name", ""))[:40], bool(data.get("rtl")))
        return {"language": True, "message": f"{len(strings)} translations imported."}
