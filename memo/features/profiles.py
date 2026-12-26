"""App profiles (how MeMo behaves in each program) and a model for each kind of task."""

import re
import uuid

from memo.ai.models import CATALOG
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
)
from memo.features.knowledge import normalize
from memo.settings import permissions
from memo.system import hotkeys
from memo.tools import control, risk
from memo.tools.base import Args, Risk, Tool, obj

TASKS = [
    ("code", "Programming", "code python javascript bug function کد برنامه تابع"),
    ("translate", "Translation", "translate ترجمه"),
    ("write", "Writing", "write essay email letter بنویس مقاله نامه ایمیل"),
    ("screen", "Screen and images", "screen click picture صفحه کلیک تصویر عکس"),
]


def task_of(text: str) -> str:
    words = set(re.findall(r"\w+", normalize(text)))
    for task, _, keywords in TASKS:
        if words & set(normalize(keywords).split()):
            return task
    return ""


class Profiles(Feature):
    id = "profiles"
    title = "App profiles and models"
    summary = "Behaviour, model, permissions and shortcuts for each program"
    group = "Agent"

    def __init__(self, hub) -> None:
        super().__init__(hub)
        self.window = ""  # the last window that was not MeMo's own
        self.editing = ""

    def data(self):
        return self.store({"profiles": [], "tasks": {}}, "profiles")

    def tick(self) -> None:
        if not self.data().load()["profiles"]:
            self.window = ""
            return
        window = control.active_window()
        if window and "memo" not in window.split("\n")[0]:
            self.window = window

    def active(self) -> dict | None:
        for profile in self.data().load()["profiles"]:
            if self.window and profile["app"].lower() in self.window.lower():
                return profile
        return None

    def context(self) -> str:
        profile = self.active()
        if not profile or not profile["instructions"]:
            return ""
        return f"The user is in {profile['name']}. For it they asked: {profile['instructions']}"

    def limits(self) -> dict[str, str]:
        profile = self.active()
        return profile["levels"] if profile else {}

    def phrase(self, said: str) -> dict | None:
        profile = self.active()
        return next(
            (
                one
                for one in (profile or {}).get("phrases", [])
                if normalize(one["say"]).strip() == normalize(said).strip()
            ),
            None,
        )

    def routine(self, sentence: str):
        return [("run_shortcut", {"say": sentence})] if self.phrase(sentence) else []

    def tools(self) -> list[Tool]:
        def level(args: Args) -> Risk:
            lines = (self.phrase(args["say"]) or {}).get("run", [])
            critical = any(risk.CRITICAL.search(x) or risk.COMMANDS.search(x) for x in lines)
            return Risk.HIGH if critical else Risk.LOW

        async def run_shortcut(args: Args) -> str:
            found = self.phrase(args["say"])
            if not found:
                raise FeatureError("That is not available.")
            steps = [{"command": line, "when": "always"} for line in found["run"]]
            self.hub.features["workflows"].runner.start(found["say"], steps, {})
            return f"Started '{found['say']}'."

        return [
            Tool("run_shortcut", "Run a phrase the user defined for the program in front.",
                 obj(["say"], say={"type": "string"}), level, run_shortcut)
        ]

    def model_for(self, text: str) -> str:
        """The model the user chose for this program or kind of task; "" for the usual one."""
        profile = self.active()
        if profile and profile.get("model"):
            return profile["model"]
        return self.data().load()["tasks"].get(task_of(text), "")

    def hotkeys(self) -> dict:
        found = {}
        profile = self.active()
        for one in (profile or {}).get("shortcuts", []):
            found[one["keys"]] = lambda command=one["run"]: self.hub.command(command)
        return found

    def _change(self, change) -> None:
        data = self.data().load()
        profile = next((one for one in data["profiles"] if one["id"] == self.editing), None)
        if not profile:
            raise FeatureError("It is no longer there.")
        change(profile)
        self.data().save(data)

    def _models(self) -> list:
        local = [(one.id, one.title) for one in CATALOG.values() if one.kind == "llm"]
        return [("", "The usual model"), *local]

    def page(self):
        data = self.data().load()
        now = self.active()
        blocks = [
            note("Permissions of a profile can only make MeMo stricter, never looser."),
            items(
                [
                    item(
                        one["name"],
                        f"{one['app']} · {one['model']} {one['instructions'][:120]}",
                        button("Edit", "edit", id=one["id"]),
                        button("Delete", "delete", "Delete this?", id=one["id"]),
                        badge="Active" if now and now["id"] == one["id"] else "",
                    )
                    for one in data["profiles"]
                ],
                "No profiles yet.",
            ),
            form(
                "create", "Create",
                field("name", "Name"),
                field("app", "Program or window title contains"),
            ),
        ]
        profile = next((one for one in data["profiles"] if one["id"] == self.editing), None)
        if profile:
            blocks += [
                heading("Edit"),
                form(
                    "behaviour", "Save",
                    field("instructions", "How MeMo should behave there", "textarea",
                          profile["instructions"]),
                    field("model", "Model", "text", profile["model"]),
                ),
                form(
                    "permission", "Save",
                    field("group", "Permission", "select",
                          options=[(g.id, g.title) for g in permissions.GROUPS]),
                    field("level", "Level", "select", "ask",
                          [("normal", "Normal"), ("ask", "Ask every time"), ("off", "Off")]),
                ),
                items(
                    [item(group, level) for group, level in profile["levels"].items()],
                    "No extra limits.",
                ),
                form(
                    "phrase", "Add",
                    field("say", "What you say"),
                    field("run", "Commands, one per line", "textarea"),
                ),
                form(
                    "shortcut", "Add",
                    field("keys", "Shortcut, for example ctrl+alt+k"),
                    field("run", "Command to run"),
                ),
                items(
                    [item(p["say"], " → ".join(p["run"])) for p in profile["phrases"]]
                    + [item(s["keys"], s["run"]) for s in profile["shortcuts"]],
                    "No shortcuts yet.",
                ),
            ]
        blocks += [
            heading("A model for each kind of task"),
            note("Local models must be downloaded first. Online, write the provider's model name."),
            form(
                "task_models", "Save",
                *[
                    field(task, label, "text", data["tasks"].get(task, ""))
                    for task, label, _ in TASKS
                ],
            ),
            items([item(model_id, title) for model_id, title in self._models()[1:]], ""),
        ]
        return blocks

    def act_create(self, args):
        name, app = (str(args.get(key, "")).strip()[:60] for key in ("name", "app"))
        if not name or not app:
            raise FeatureError("Give a name and the program.")
        data = self.data().load()
        profile = {"id": uuid.uuid4().hex, "name": name, "app": app, "instructions": "",
                   "model": "", "levels": {}, "phrases": [], "shortcuts": []}
        data["profiles"].append(profile)
        self.data().save(data)
        self.editing = profile["id"]

    def act_edit(self, args):
        self.editing = str(args.get("id", ""))

    def act_delete(self, args):
        data = self.data().load()
        data["profiles"] = [one for one in data["profiles"] if one["id"] != args.get("id")]
        self.data().save(data)

    def act_behaviour(self, args):
        self._change(
            lambda p: p.update(
                instructions=str(args.get("instructions", ""))[:1000],
                model=str(args.get("model", "")).strip()[:100],
            )
        )
        return "Saved."

    def act_permission(self, args):
        group, level = str(args.get("group")), str(args.get("level"))
        if level not in permissions.LEVELS or group not in {g.id for g in permissions.GROUPS}:
            raise FeatureError("That is not available.")

        def change(profile):
            if level == "normal":
                profile["levels"].pop(group, None)
            else:
                profile["levels"][group] = level

        self._change(change)
        return "Saved."

    def act_phrase(self, args):
        say = str(args.get("say", "")).strip()[:120]
        run = [line.strip() for line in str(args.get("run", "")).splitlines() if line.strip()]
        if not say or not run:
            raise FeatureError("Write what you say and the commands.")
        self._change(lambda p: p["phrases"].append({"say": say, "run": run[:20]}))

    def act_shortcut(self, args):
        keys, run = hotkeys.parse(str(args.get("keys", ""))), str(args.get("run", "")).strip()
        if not keys or not run:
            raise FeatureError("Write a shortcut like ctrl+alt+k and a command.")
        self._change(lambda p: p["shortcuts"].append({"keys": keys, "run": run[:500]}))

    def act_task_models(self, args):
        data = self.data().load()
        data["tasks"] = {t: str(args.get(t, "")).strip()[:100] for t, _, _ in TASKS if args.get(t)}
        self.data().save(data)
        return "Saved."
