"""Smart suggestions. They are only offered: nothing runs until the user presses a button."""

from collections import Counter, defaultdict
from datetime import date, datetime, timedelta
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
from memo.features.common import source
from memo.features.knowledge import normalize
from memo.tools import control

# What fits a kind of file: (endings, feature, why)
TOOLS_FOR = (
    ((".csv", ".xlsx", ".json"), "analysis", "Statistics, charts and filters"),
    ((".xlsx",), "spreadsheet", "Formulas, errors and formatting"),
    ((".docx", ".md", ".pdf", ".txt"), "documents", "Edit, summarize and compare"),
    ((".docx", ".md", ".txt", ".pdf"), "presentations", "Make slides from it"),
    ((".mp4", ".mkv", ".mov", ".webm", ".mp3", ".wav", ".m4a", ".ogg"), "mediastudio",
     "Cut, subtitle and extract sound"),
    ((".png", ".jpg", ".jpeg", ".webp", ".bmp", ".gif", ".mp3", ".wav", ".mp4"), "conversion",
     "Convert to another format"),
    ((".db", ".sqlite", ".sqlite3"), "database", "Look into the tables"),
    ((".zip", ".tar", ".gz"), "archive", "See the content and extract"),
    ((".py", ".js", ".ts", ".go", ".rs", ".java", ".c", ".cpp"), "coding",
     "Explain, change and test"),
)
# What fits the window in front.
WINDOWS = (
    (("code", "pycharm", "sublime", "vim", "idea"), "coding"),
    (("excel", "calc", ".xlsx", ".csv"), "spreadsheet"),
    (("word", "writer", ".docx", ".pdf"), "documents"),
    (("terminal", "powershell", "konsole", "cmd.exe"), "terminal"),
    (("firefox", "chrome", "edge"), "browser"),
)
# Words in an error, and what usually helps.
FIXES = (
    (("permission", "denied", "not allowed"), "access",
     "Check the permission on the Access page."),
    (("not found", "no such", "does not exist"), "path",
     "Check the name or the folder; use the Smart Search page."),
    (("timed out", "timeout", "too long"), "time", "Try a smaller task or a faster model."),
    (("connect", "network", "internet", "resolve"), "network",
     "Check the connection on the Network page."),
    (("memory",), "memory", "Choose a smaller model in Settings."),
)
HIDE_AFTER = 3


class Suggestions(Feature):
    id = "suggestions"
    title = "Smart suggestions"
    summary = "Shortcuts, tools and fixes that fit what you do; you decide"
    group = "Productivity"

    def __init__(self, hub) -> None:
        super().__init__(hub)
        self.file: Path | None = None

    def data(self):
        return self.store({"on": True, "dismissed": {}, "kinds": {}, "accepted": {}})

    def _repeats(self) -> list[dict]:
        history = self.hub.controller.command_history()
        counts = Counter(normalize(c["text"]) for c in history)
        original = {normalize(c["text"]): c["text"] for c in reversed(history)}
        found = [{"id": f"repeat:{words}", "kind": "shortcut",
                  "title": "Make a shortcut for a repeated command",
                  "detail": f"{original[words]} ({n}×)", "do": "shortcut",
                  "command": original[words]}
                 for words, n in counts.most_common(5) if n >= 3 and len(words) > 3]
        # The same command around the same hour on several days can be scheduled.
        when: dict = defaultdict(set)
        limit = (date.today() - timedelta(14)).isoformat()
        for entry in history:
            if entry["time"][:10] >= limit:
                stamp = datetime.fromisoformat(entry["time"])
                when[normalize(entry["text"]), stamp.hour].add(stamp.date())
        for (words, hour), seen in when.items():
            if len(seen) >= 3 and len(words) > 3:
                found.append({"id": f"daily:{words}:{hour}", "kind": "automation",
                              "title": "Run this every day by itself?",
                              "detail": f"{original[words]} — {hour:02d}:00", "do": "schedule",
                              "command": original[words], "time": f"{hour:02d}:00"})
        return found

    def _fixes(self) -> list[dict]:
        found, seen = [], set()
        for command in self.hub.features["mission"].missions()[:30]:
            problems = [s["result"] for s in command["steps"] if not s["ok"]]
            if command["status"] == "Failed":
                problems.append(command["reply"])
            words = normalize(" ".join(map(str, problems)))
            for signs, name, advice in FIXES:
                if name not in seen and any(sign in words for sign in signs):
                    seen.add(name)
                    found.append({"id": f"fix:{name}:{command['id']}", "kind": "fix",
                                  "title": advice, "detail": command["command"]})
        return found

    def _window(self) -> list[dict]:
        window = control.active_window().lower()
        for signs, feature in WINDOWS:
            if any(sign in window for sign in signs):
                return [self._tool(feature, "For the window you are using",
                                   window.replace("\n", ": ")[:80])]
        return []

    def _tool(self, feature: str, title: str, detail: str) -> dict:
        return {"id": f"tool:{feature}:{title}", "kind": "tool", "title": title,
                "detail": detail, "do": "open", "feature": feature}

    def found(self) -> list[dict]:
        saved = self.data().load()
        if not saved["on"]:
            return []
        every = []
        if self.file:
            every += [self._tool(feature, why, self.file.name)
                      for endings, feature, why in TOOLS_FOR
                      if self.file.suffix.lower() in endings]
        every += [*self._window(), *self._repeats(), *self._fixes()]
        # Kinds the user keeps dismissing are not offered; accepted ones come first.
        kept = [s for s in every if s["id"] not in saved["dismissed"]
                and saved["kinds"].get(s["kind"], 0) - saved["accepted"].get(s["kind"], 0)
                < HIDE_AFTER]
        return sorted(kept, key=lambda s: -saved["accepted"].get(s["kind"], 0))

    def page(self):
        saved = self.data().load()
        blocks = [
            note("Suggestions are worked out on this computer. None is carried out unless you "
                 "press its button."),
            buttons(button("Turn suggestions off", "switch", on=False) if saved["on"]
                    else button("Turn suggestions on", "switch", on=True),
                    button("Forget my choices", "forget")),
        ]
        if not saved["on"]:
            return blocks
        blocks.append(form("choose", "Suggest a tool", field("path", "File", "file")))
        found = self.found()
        labels = {"shortcut": "Create", "schedule": "Schedule"}
        for one in found:
            # Fixed sentences are translated; what the user wrote is shown as it is.
            extra = []
            if one.get("do") == "open":
                extra = [button(self.hub.features[one["feature"]].title, "accept", id=one["id"])]
            elif "do" in one:
                extra = [button(labels[one["do"]], "accept", id=one["id"])]
            blocks += [heading(one["title"]), items(
                [item(one["detail"], "", *extra, button("Dismiss", "dismiss", id=one["id"]))],
                "")]
        if not found:
            blocks.append(note("Nothing to suggest right now."))
        return blocks

    def _find(self, key: str) -> dict:
        one = next((s for s in self.found() if s["id"] == key), None)
        if not one:
            raise FeatureError("It is no longer there.")
        return one

    def _learn(self, table: str, one: dict) -> None:
        store = self.data()
        saved = store.load()
        saved[table][one["kind"]] = saved[table].get(one["kind"], 0) + 1
        if table == "kinds":
            saved["dismissed"][one["id"]] = True
        store.save(saved)

    def act_choose(self, args):
        self.file = source(args.get("path"))

    def act_accept(self, args):
        one = self._find(str(args.get("id", "")))
        result = None
        if one.get("do") == "open":
            result = {"open": one["feature"]}
        elif one.get("do") == "shortcut":
            flows = self.hub.features["workflows"]
            flows.add(one["command"][:40], one["command"][:40], [one["command"]])
            result = "Saved. Change its phrase on the Workflows page."
        elif one.get("do") == "schedule":
            if problem := self.hub.controller.add_schedule(one["command"], "daily", one["time"]):
                raise FeatureError(problem)
            result = "Scheduled. It can be removed on the Tasks page."
        self._learn("accepted", one)
        if one.get("do") != "open":
            store = self.data()
            saved = store.load()
            saved["dismissed"][one["id"]] = True
            store.save(saved)
        return result

    def act_dismiss(self, args):
        self._learn("kinds", self._find(str(args.get("id", ""))))

    def act_switch(self, args):
        store = self.data()
        store.save({**store.load(), "on": bool(args.get("on"))})

    def act_forget(self, _):
        self.data().save({"on": self.data().load()["on"], "dismissed": {}, "kinds": {},
                          "accepted": {}})
