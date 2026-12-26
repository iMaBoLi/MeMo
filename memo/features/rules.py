"""Rules: when something happens, run a command. Everything that ran is listed."""

import logging
import time
import uuid
from datetime import datetime
from pathlib import Path

from memo.features.base import (
    Feature,
    FeatureError,
    button,
    buttons,
    field,
    form,
    heading,
    item,
    items,
    note,
)
from memo.system import resources
from memo.tools import control

log = logging.getLogger(__name__)

EVENTS = [
    ("start", "When MeMo starts"),
    ("window", "When a window with this text comes to the front"),
    ("file", "When a new file appears in this folder"),
    ("battery", "When the battery is below this percent"),
    ("disk", "When free disk space is below this many GB"),
    ("reminder", "When a reminder containing this text fires"),
    ("finished", "When a task finishes"),
]
COOLDOWN = 60


class Rules(Feature):
    id = "rules"
    title = "Automatic rules"
    summary = "Run a command when something happens"
    group = "Automation"
    live = True

    def __init__(self, hub) -> None:
        super().__init__(hub)
        self._seen: dict[str, object] = {}  # what each rule saw last, to fire on change only
        self._started = False
        self._next = 0.0

    def data(self):
        return self.store({"rules": [], "log": [], "paused": False}, "rules")

    def check(self, rule: dict) -> bool:
        """True when what the rule waits for has just happened."""
        key, kind, value = rule["id"], rule["event"], rule["value"]
        if kind == "window":
            now = value.lower() in control.active_window().lower()
        elif kind == "battery":
            level = resources.battery()
            now = level is not None and level < float(value or 0)
        elif kind == "disk":
            now = resources.free_disk_gb(self.hub.data_dir) < float(value or 0)
        elif kind == "file":
            folder = Path(value).expanduser()
            found = {one.name for one in folder.iterdir()} if folder.is_dir() else set()
            before = self._seen.get(key)
            self._seen[key] = found
            return before is not None and bool(found - before)
        else:
            return False
        before = self._seen.get(key)
        self._seen[key] = now
        return now and before is False

    def fire(self, rule: dict, why: str) -> bool:
        data = self.data().load()
        stored = next((one for one in data["rules"] if one["id"] == rule["id"]), None)
        if not stored or time.time() - stored.get("last", 0) < COOLDOWN:
            return False
        stored["last"] = time.time()
        stored["count"] = stored.get("count", 0) + 1
        entry = {"rule": stored["name"], "command": stored["command"], "why": why,
                 "when": datetime.now().isoformat(timespec="seconds")}
        data["log"] = [entry, *data["log"]][:100]
        self.data().save(data)
        self.hub.command(stored["command"])
        return True

    def active(self, *events: str) -> list[dict]:
        data = self.data().load()
        if data["paused"] or self.hub.quiet():
            return []
        return [one for one in data["rules"] if one["enabled"] and one["event"] in events]

    def tick(self) -> None:
        if not self.hub.controller._assistant:
            return
        if not self._started:
            self._started = True
            for rule in self.active("start"):
                self.fire(rule, "start")
        if time.monotonic() < self._next:
            return
        self._next = time.monotonic() + 3
        for rule in self.active("window", "battery", "disk", "file"):
            try:
                if self.check(rule):
                    self.fire(rule, rule["event"])
            except (OSError, ValueError):
                log.warning("Rule %s failed", rule["name"], exc_info=True)

    def observe(self, kind: str, data: dict) -> None:
        if kind == "reminder":
            for rule in self.active("reminder"):
                if rule["value"].lower() in str(data.get("text", "")).lower():
                    self.fire(rule, "reminder")
        elif kind == "reply":
            # The cooldown keeps a rule from being set off by its own command.
            for rule in self.active("finished"):
                self.fire(rule, "finished")

    def page(self):
        data = self.data().load()
        names = dict(EVENTS)
        return [
            buttons(
                button("Resume all rules", "pause", on=False)
                if data["paused"]
                else button("Pause all rules", "pause", on=True)
            ),
            items(
                [
                    item(
                        rule["name"],
                        f"{rule['value']} → {rule['command']} ({rule.get('count', 0)}×)",
                        button(
                            "Turn off" if rule["enabled"] else "Turn on", "toggle", id=rule["id"]
                        ),
                        button("Delete", "delete", "Delete this?", id=rule["id"]),
                        badge=names[rule["event"]],
                    )
                    for rule in data["rules"]
                ],
                "No rules yet.",
            ),
            form(
                "create", "Create",
                field("name", "Name"),
                field("event", "When", "select", "window", EVENTS),
                field("value", "Text, folder or number"),
                field("command", "Command to run"),
            ),
            note("A rule runs at most once a minute, and risky actions still ask you first."),
            heading("What ran by itself"),
            items(
                [
                    item(one["command"], f"{one['rule']} · {one['when'].replace('T', ' ')}")
                    for one in data["log"][:30]
                ],
                "Nothing yet.",
            ),
        ]

    def act_create(self, args):
        event, value = str(args.get("event")), str(args.get("value", "")).strip()[:300]
        command = str(args.get("command", "")).strip()[:500]
        if event not in dict(EVENTS) or not command:
            raise FeatureError("Choose an event and write the command.")
        if event in ("window", "file", "reminder") and not value:
            raise FeatureError("Give the text or folder to watch.")
        if event in ("battery", "disk"):
            float(value)
        data = self.data().load()
        name = str(args.get("name", "")).strip()[:60] or command[:40]
        data["rules"].append({"id": uuid.uuid4().hex, "name": name, "event": event,
                              "value": value, "command": command, "enabled": True})
        self.data().save(data)
        return "Saved."

    def act_toggle(self, args):
        data = self.data().load()
        for rule in data["rules"]:
            if rule["id"] == args.get("id"):
                rule["enabled"] = not rule["enabled"]
        self.data().save(data)

    def act_delete(self, args):
        data = self.data().load()
        data["rules"] = [one for one in data["rules"] if one["id"] != args.get("id")]
        self.data().save(data)

    def act_pause(self, args):
        data = self.data().load()
        data["paused"] = args.get("on") is True
        self.data().save(data)
