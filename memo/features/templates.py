"""A library of command and workflow templates, to use, share and limit."""

import json
import re
import uuid
from datetime import datetime
from pathlib import Path

from memo.core.audit import redact
from memo.features.base import (
    Feature,
    FeatureError,
    button,
    field,
    form,
    heading,
    item,
    items,
    note,
    text,
)
from memo.features.flows import VARIABLE, fill
from memo.features.knowledge import normalize
from memo.settings import permissions

CATEGORIES = ["Programming", "Data analysis", "Content", "Personal"]


def built(name, category, steps, groups=()):
    return {"id": f"builtin-{name}", "name": name, "category": category, "steps": steps,
            "groups": list(groups), "builtin": True}


BUILT_IN = [
    built("Review a file", "Programming",
          ["read {path} and point out bugs and unclear code, without changing it"], ["read"]),
    built("Explain a project", "Programming",
          ["list the folder {folder} and explain how the project is organised"], ["find", "read"]),
    built("Summarize a data file", "Data analysis",
          ["read {path} and tell me the columns, the number of rows and anything unusual"],
          ["read"]),
    built("Draft a post", "Content",
          ["write a short post about {topic} and copy it to the clipboard"], ["clipboard"]),
    built("Start the day", "Personal",
          ["list my open tasks", "tell me today's date and time"], ["tasks", "info"]),
]


def without_personal(text: str) -> str:
    """For sharing: no home folder, e-mail addresses, phone numbers or secrets."""
    text = redact(text.replace(str(Path.home()), "{home}"))
    text = re.sub(r"[\w.+-]+@[\w-]+\.[\w.]+", "{email}", text)
    text = re.sub(r"(?:[A-Za-z]:\\Users\\|/home/|/Users/)[^\\/\s]+", "{home}", text)
    return re.sub(r"\+?\d[\d -]{8,}\d", "{number}", text)


def valid(entry) -> dict:
    """An imported template, reduced to the fields a template may have."""
    try:
        steps = [str(line)[:500] for line in entry["steps"]][:20]
        groups = [one.id for one in permissions.GROUPS if one.id in entry.get("groups", [])]
        name = str(entry["name"]).strip()[:60]
        if not name or not steps:
            raise ValueError
        category = str(entry.get("category", "Personal"))[:40]
    except (KeyError, TypeError, ValueError, AttributeError) as error:
        raise FeatureError("This is not a template file.") from error
    # Without a list of permissions it gets the harmless ones only.
    return {"id": uuid.uuid4().hex, "name": name, "category": category, "steps": steps,
            "groups": groups or ["info", "find"]}


class Templates(Feature):
    id = "templates"
    title = "Template library"
    summary = "Ready commands for code, data and writing"
    group = "Automation"

    def __init__(self, hub) -> None:
        super().__init__(hub)
        self.query = ""
        self.chosen = ""

    def data(self):
        return self.store([], "templates")

    def all(self) -> list[dict]:
        return BUILT_IN + self.data().load()

    def one(self, key: str) -> dict:
        found = next((one for one in self.all() if one["id"] == key), None)
        if not found:
            raise FeatureError("It is no longer there.")
        return found

    def page(self):
        words = normalize(self.query).split()
        rows = []
        for entry in self.all():
            if not all(w in normalize(f"{entry['name']} {entry['category']}") for w in words):
                continue
            allowed = ", ".join(entry["groups"]) or "all permissions"
            extra = [] if entry.get("builtin") else [
                button("Delete", "delete", "Delete this?", id=entry["id"])
            ]
            rows.append(
                item(
                    entry["name"],
                    " → ".join(entry["steps"])[:200] + f"\n{allowed}",
                    button("Use", "choose", id=entry["id"]),
                    button("Export", "export", id=entry["id"]),
                    *extra,
                    badge=entry["category"],
                )
            )
        blocks = [form("search", "Search", field("query", "Name or category", value=self.query))]
        if self.chosen:
            entry = self.one(self.chosen)
            names = sorted({n for line in entry["steps"] for n in VARIABLE.findall(line)})
            blocks += [
                heading("Use"),
                note("Fill in the blanks, then run it."),
                form("use", "Run", *[field(f"v_{name}", name) for name in names]),
            ]
        blocks += [
            items(rows, "Nothing was found."),
            heading("New template"),
            form(
                "create", "Save",
                field("name", "Name"),
                field("category", "Category", "select", "Personal", CATEGORIES),
                field("steps", "Commands, one per line", "textarea"),
                field("groups", "Allowed permissions, separated by commas (empty means all)"),
            ),
            text(", ".join(group.id for group in permissions.GROUPS)),
            form("import_file", "Import", field("path", "Template file", "file")),
        ]
        return blocks

    def act_search(self, args):
        self.query = str(args.get("query", ""))[:100]

    def act_choose(self, args):
        self.chosen = self.one(str(args.get("id")))["id"]

    def act_use(self, args):
        entry = self.one(self.chosen)
        values = {key[2:]: str(value) for key, value in args.items() if key.startswith("v_")}
        if not all(values.values()):
            raise FeatureError("Fill in every blank.")
        steps = [{"command": fill(line, values), "when": "always"} for line in entry["steps"]]
        self.hub.features["workflows"].runner.start(entry["name"], steps, {}, entry["groups"])
        self.chosen = ""
        return "Started."

    def act_create(self, args):
        wanted = [one.strip() for one in str(args.get("groups", "")).split(",") if one.strip()]
        known = {group.id for group in permissions.GROUPS}
        if unknown := [one for one in wanted if one not in known]:
            raise FeatureError(f"Unknown permission: {', '.join(unknown)}")
        steps = [line.strip() for line in str(args.get("steps", "")).splitlines() if line.strip()]
        name = str(args.get("name", "")).strip()[:60]
        if not name or not steps:
            raise FeatureError("Give a name and at least one command.")
        entry = {"id": uuid.uuid4().hex, "name": name, "category": str(args.get("category")),
                 "steps": steps[:20], "groups": wanted}
        self.data().save([*self.data().load(), entry])
        return "Saved."

    def act_export(self, args):
        entry = self.one(str(args.get("id")))
        shared = {
            "name": without_personal(entry["name"]),
            "category": entry["category"],
            "steps": [without_personal(line) for line in entry["steps"]],
            "groups": entry["groups"],
        }
        folder = self.hub.data_dir / "data" / "exports"
        folder.mkdir(parents=True, exist_ok=True)
        path = folder / f"template-{datetime.now():%Y%m%d-%H%M%S}.json"
        path.write_text(json.dumps([shared], ensure_ascii=False, indent=2), encoding="utf-8")
        return {"output": str(path)}

    def act_import_file(self, args):
        path = Path(str(args.get("path", ""))).expanduser()
        if not path.is_file() or path.stat().st_size > 200_000:
            raise FeatureError("This is not a template file.")
        found = json.loads(path.read_text(encoding="utf-8-sig"))
        entries = [valid(one) for one in (found if isinstance(found, list) else [found])]
        self.data().save([*self.data().load(), *entries[:100]])
        return "Imported."

    def act_delete(self, args):
        self.data().save([one for one in self.data().load() if one["id"] != args.get("id")])
        self.chosen = ""
