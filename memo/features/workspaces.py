"""Workspaces: which programs are open and where their windows are, to bring back."""

import asyncio
import logging
import uuid

from memo.features.base import (
    Feature,
    FeatureError,
    button,
    field,
    form,
    item,
    items,
    note,
)
from memo.features.knowledge import normalize
from memo.system import windows
from memo.tools.base import Args, Risk, Tool, obj

log = logging.getLogger(__name__)

KINDS = ["Coding", "Gaming", "Study", "Work", "Other"]


class Workspaces(Feature):
    id = "workspaces"
    title = "Workspaces"
    summary = "Save your open programs and window layout, and bring them back"
    group = "Productivity"

    def __init__(self, hub) -> None:
        super().__init__(hub)
        self.preview = ""
        self._placing: dict | None = None  # windows still to be put in place

    def data(self):
        return self.store([], "workspaces")

    def capture(self) -> list[dict]:
        found = [one for one in windows.listed() if "memo" not in one["program"].lower()]
        keys = ("program", "path", "title", "x", "y", "width", "height")
        return [{key: one.get(key, "") for key in keys} for one in found]

    def find(self, key: str) -> dict:
        for one in self.data().load():
            if key == one["id"] or normalize(key) == normalize(one["name"]):
                return one
        raise FeatureError("It is no longer there.")

    def plan(self, space: dict) -> tuple[list[tuple], list[dict]]:
        """What restoring would do: (open window, saved place) pairs, and what to start."""
        free = list(windows.listed())
        moves, missing = [], []
        for saved in space["windows"]:
            same = [w for w in free if w["program"].lower() == saved["program"].lower()]
            same.sort(key=lambda w: w["title"] != saved["title"])
            if same:
                free.remove(same[0])
                moves.append((same[0], saved))
            else:
                missing.append(saved)
        return moves, missing

    def restore(self, key: str) -> str:
        space = self.find(key)
        moves, missing = self.plan(space)
        screens = windows.monitors()
        for window, saved in moves:
            windows.move(window["id"], *windows.fit(saved, screens))
        started = 0
        for path in dict.fromkeys(one["path"] for one in missing if one["path"]):
            try:
                windows.start(path)
                started += 1
            except OSError:
                log.warning("Could not start %s", path, exc_info=True)
        for program in space.get("open", []):
            try:
                windows.open_path(program)
                started += 1
            except OSError:
                log.warning("Could not open %s", program, exc_info=True)
        self._placing = {"space": {**space, "windows": missing}, "tries": 8} if missing else None
        return f"Moved {len(moves)} windows and opened {started} programs."

    def tick(self) -> None:
        if not self._placing:
            return
        moves, missing = self.plan(self._placing["space"])
        screens = windows.monitors()
        for window, saved in moves:
            windows.move(window["id"], *windows.fit(saved, screens))
        self._placing["space"]["windows"] = missing
        self._placing["tries"] -= 1
        if not missing or not self._placing["tries"]:
            self._placing = None

    def routine(self, sentence: str):
        said = normalize(sentence).strip()
        for space in self.data().load():
            name = normalize(space["name"])
            if said in (f"workspace {name}", normalize(f"فضای کاری {space['name']}")):
                return [("open_workspace", {"name": space["name"]})]
        return []

    def tools(self) -> list[Tool]:
        async def open_workspace(args: Args) -> str:
            return await asyncio.to_thread(self.restore, args["name"])

        return [
            Tool("open_workspace", "Restore a saved workspace: its programs and window places.",
                 obj(["name"], name={"type": "string"}), Risk.MEDIUM, open_workspace)
        ]

    def page(self):
        blocks = []
        if not windows.available():
            blocks.append(note("Install wmctrl to list and arrange windows on Linux."))
        rows = []
        for space in self.data().load():
            programs = ", ".join(dict.fromkeys(w["program"] for w in space["windows"]))
            screens = ", ".join(f"{s['width']}×{s['height']}" for s in space["monitors"])
            rows.append(
                item(
                    space["name"],
                    f"{programs}\n{screens}",
                    button("Restore", "restore",
                           "Move windows and open programs for this workspace?", id=space["id"]),
                    button("Preview", "show", id=space["id"]),
                    button("Save current layout here", "update", "Replace the saved layout?",
                           id=space["id"]),
                    button("Delete", "delete", "Delete this?", id=space["id"]),
                    badge=space["kind"],
                )
            )
        blocks += [items(rows, "No workspaces yet.")]
        if self.preview:
            moves, missing = self.plan(self.find(self.preview))
            blocks.append(
                items(
                    [item(w["title"], w["program"], badge="Move") for w, _ in moves]
                    + [item(w["title"], w["path"], badge="Open") for w in missing],
                    "Nothing to change.",
                )
            )
        blocks += [
            form(
                "save", "Save current layout",
                field("name", "Name"),
                field("kind", "Category", "select", "Work", KINDS),
                field("open", "Also open these files or folders, one per line", "textarea"),
            ),
            note("Other windows are left alone; nothing is closed or minimized."),
        ]
        return blocks

    def act_save(self, args):
        name = str(args.get("name", "")).strip()[:60]
        if not name:
            raise FeatureError("Give it a name.")
        extra = [line.strip() for line in str(args.get("open", "")).splitlines() if line.strip()]
        space = {"id": uuid.uuid4().hex, "name": name, "kind": str(args.get("kind", "Work")),
                 "windows": self.capture(), "monitors": windows.monitors(), "open": extra[:30]}
        rest = [one for one in self.data().load() if one["name"] != name]
        self.data().save([*rest, space])
        return "Saved."

    def act_update(self, args):
        spaces = self.data().load()
        for space in spaces:
            if space["id"] == args.get("id"):
                space["windows"], space["monitors"] = self.capture(), windows.monitors()
        self.data().save(spaces)
        return "Saved."

    def act_show(self, args):
        self.preview = self.find(str(args.get("id")))["id"]

    def act_restore(self, args):
        return self.restore(str(args.get("id")))

    def act_delete(self, args):
        self.data().save([one for one in self.data().load() if one["id"] != args.get("id")])
        self.preview = ""
