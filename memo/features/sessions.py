"""Work sessions: the goal, files, programs and history of one piece of work."""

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
)
from memo.system import windows


def now() -> str:
    return datetime.now().isoformat(sep=" ", timespec="minutes")


class Sessions(Feature):
    id = "sessions"
    title = "Work sessions"
    summary = "Keep the goal, files and history of each piece of work"
    group = "Productivity"

    def __init__(self, hub) -> None:
        super().__init__(hub)
        self.shown = ""

    def data(self):
        return self.store({"sessions": [], "current": ""}, "sessions")

    def _change(self, key: str, change) -> None:
        data = self.data().load()
        session = next((one for one in data["sessions"] if one["id"] == key), None)
        if not session:
            raise FeatureError("It is no longer there.")
        change(session, data)
        self.data().save(data)

    def observe(self, kind: str, event: dict) -> None:
        if kind != "mission":
            return
        data = self.data().load()
        for session in data["sessions"]:
            if session["id"] == data["current"]:
                entry = [now(), redact(str(event.get("text", "")))[:300]]
                session["history"] = [entry, *session["history"]][:200]
                self.data().save(data)

    def page(self):
        data = self.data().load()
        rows = [
            item(
                one["name"],
                f"{one['goal']}\n{one['created']}",
                button("Continue", "resume", "Open its files and programs?", id=one["id"]),
                button("Details", "show", id=one["id"]),
                button("Reopen" if one["status"] != "Open" else "Close", "close", id=one["id"]),
                button("Archive", "archive", id=one["id"]),
                badge="Current" if one["id"] == data["current"] else one["status"],
            )
            for one in data["sessions"]
            if one["status"] != "Archived" or one["id"] == self.shown
        ]
        blocks = [
            items(rows, "No sessions yet."),
            form("create", "Create", field("name", "Name"), field("goal", "Topic and goal")),
        ]
        shown = next((one for one in data["sessions"] if one["id"] == self.shown), None)
        if shown:
            blocks += [
                heading("Details"),
                items(
                    [
                        item(path, "", button("Remove", "remove", path=path))
                        for path in shown["files"]
                    ],
                    "No files yet.",
                ),
                form("add_file", "Add", field("path", "File or folder", "file")),
                items([item(p["program"], p["title"]) for p in shown["apps"]], "No programs yet."),
                form("add_note", "Add", field("note", "Note")),
                items([item(text, when) for when, text in shown["history"][:50]], "Nothing yet."),
            ]
        blocks.append(note("Sessions stay on this computer."))
        archived = [one for one in data["sessions"] if one["status"] == "Archived"]
        if archived:
            blocks += [
                heading("Archive"),
                items(
                    [item(one["name"], one["goal"], button("Details", "show", id=one["id"]))
                     for one in archived],
                    "",
                ),
            ]
        return blocks

    def act_create(self, args):
        name = str(args.get("name", "")).strip()[:60]
        if not name:
            raise FeatureError("Give it a name.")
        data = self.data().load()
        session = {"id": uuid.uuid4().hex, "name": name, "goal": str(args.get("goal", ""))[:500],
                   "created": now(), "status": "Open", "files": [], "history": [],
                   "apps": self._apps()}
        data["sessions"].insert(0, session)
        data["current"] = self.shown = session["id"]
        self.data().save(data)

    def _apps(self) -> list[dict]:
        return [
            {"program": w["program"], "path": w.get("path", ""), "title": w["title"][:120]}
            for w in windows.listed()
            if "memo" not in w["program"].lower()
        ][:20]

    def act_show(self, args):
        self.shown = str(args.get("id"))

    def act_resume(self, args):
        key = str(args.get("id"))
        opened = []

        def change(session, data):
            data["current"], session["status"] = session["id"], "Open"
            running = {w["program"].lower() for w in windows.listed()}
            for app in session["apps"]:
                if app["path"] and app["program"].lower() not in running:
                    try:
                        windows.start(app["path"])
                        opened.append(app["program"])
                    except OSError:
                        pass
            for path in session["files"]:
                try:
                    windows.open_path(path)
                    opened.append(path)
                except OSError:
                    pass
            session["history"].insert(0, [now(), "▶"])

        self._change(key, change)
        self.shown = key
        return {"output": "\n".join(opened) or "-"}

    def act_add_file(self, args):
        path = str(args.get("path", "")).strip()
        if not path or not Path(path).expanduser().exists():
            raise FeatureError("That file or folder does not exist.")
        self._change(self.shown, lambda s, _: s["files"].append(str(Path(path).expanduser())))

    def act_remove(self, args):
        self._change(
            self.shown, lambda s, _: s.update(files=[f for f in s["files"] if f != args["path"]])
        )

    def act_add_note(self, args):
        if text := redact(str(args.get("note", "")).strip())[:500]:
            self._change(self.shown, lambda s, _: s["history"].insert(0, [now(), text]))

    def _set_status(self, key: str, status) -> None:
        def change(session, data):
            session["status"] = status(session["status"])
            if session["status"] != "Open" and data["current"] == session["id"]:
                data["current"] = ""

        self._change(key, change)

    def act_close(self, args):
        self._set_status(str(args.get("id")), lambda s: "Closed" if s == "Open" else "Open")

    def act_archive(self, args):
        self._set_status(str(args.get("id")), lambda s: "Archived")
