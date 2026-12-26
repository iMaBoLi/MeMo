"""One search over programs, documents, files, tasks, notes and what MeMo did."""

import asyncio
import os
import time
from pathlib import Path
from urllib.parse import quote_plus

from memo.features.base import Feature, FeatureError, button, field, form, heading, item, items
from memo.features.knowledge import normalize
from memo.system import clipboard, windows
from memo.tools import files
from memo.tools.base import Args, Risk, Tool, obj

SHOWN = 8
MAX_SCANNED = 20_000
SECONDS = 3
SKIPPED = {"node_modules", "__pycache__", "venv", "AppData"}


def matches(words: list[str], text: str) -> bool:
    text = normalize(text)
    return all(word in text for word in words)


def find_files(words: list[str]) -> list[Path]:
    """By name, in the home folder; stops after a few seconds."""
    found, scanned, end = [], 0, time.monotonic() + SECONDS
    for folder, names, filenames in os.walk(Path.home()):
        names[:] = [n for n in names if not n.startswith(".") and n not in SKIPPED]
        scanned += len(filenames)
        for name in filenames:
            if matches(words, name):
                try:
                    found.append(files.resolve(str(Path(folder) / name)))
                except files.ToolError:
                    continue
        if len(found) >= SHOWN or scanned > MAX_SCANNED or time.monotonic() > end:
            break
    return found[:SHOWN]


class Search(Feature):
    id = "search"
    title = "Search everything"
    summary = "Programs, documents, files, tasks, notes and history"
    group = "Knowledge"

    def __init__(self, hub) -> None:
        super().__init__(hub)
        self.query = ""

    def results(self, query: str) -> dict[str, list[tuple[str, str]]]:
        """Kind -> [(title, detail)]."""
        words = normalize(query).split()[:8]
        if not words:
            return {}
        controller, features = self.hub.controller, self.hub.features
        notes = self.hub.data_dir / "data" / "notes.txt"
        lines = notes.read_text(encoding="utf-8").splitlines() if notes.is_file() else []
        opened = windows.listed() if windows.available() else []
        found = {
            "Windows": [
                (one["title"], one["program"]) for one in opened
                if matches(words, f"{one['title']} {one['program']}")
            ],
            "Sessions": [
                (one["name"], one["goal"]) for one in features["sessions"].data().load()["sessions"]
                if matches(words, f"{one['name']} {one['goal']}")
            ],
            "Programs": [
                (app["name"], app["path"])
                for app in features["apps"].find(query)
            ],
            "Documents": [
                (path, part[:200]) for path, part in features["knowledge"].index.search(query)
            ],
            "Files": [(path.name, str(path)) for path in find_files(words)],
            "Tasks": [
                (task["title"], task["due"])
                for task in controller.tasks()
                if matches(words, task["title"])
            ],
            "Notes": [(line, "") for line in reversed(lines) if matches(words, line)],
            "Memory": [
                (fact, "") for fact in controller.facts() if matches(words, fact)
            ],
            "History": [
                (one["text"], one["time"])
                for one in controller.command_history()
                if matches(words, one["text"])
            ],
        }
        return {kind: rows[:SHOWN] for kind, rows in found.items() if rows}

    def tools(self) -> list[Tool]:
        async def search_everything(args: Args) -> str:
            found = await asyncio.to_thread(self.results, args["query"])
            return "\n".join(
                f"{kind}: {title} {detail[:120]}"
                for kind, rows in found.items()
                for title, detail in rows
            ) or "Nothing found."

        return [
            Tool(
                "search_everything",
                "Search installed programs, indexed documents, file names, tasks, notes and "
                "past commands at once.",
                obj(["query"], query={"type": "string"}),
                Risk.LOW,
                search_everything,
                parallel=True,
            )
        ]

    def page(self):
        blocks = [form("search", "Search", field("query", "Search", value=self.query))]
        found = self.results(self.query)
        for kind, rows in found.items():
            made = []
            for title, detail in rows:
                if kind == "Programs":
                    action = button("Open", "program", name=title)
                elif kind == "Windows":
                    action = button("Show", "window", title=title)
                elif kind == "History":
                    action = button("Run again", "run", text=title)
                elif kind in ("Files", "Documents"):
                    action = button("Copy the path", "copy",
                                    text=detail if kind == "Files" else title)
                else:
                    action = button("Copy", "copy", text=title)
                made.append(item(title, detail, action))
            blocks += [heading(kind), items(made, "")]
        if self.query:
            if not found:
                blocks.append(items([], "Nothing found."))
            blocks.append(
                {"type": "buttons", "buttons": [button("Search the web", "web")]}
            )
        return blocks

    def act_search(self, args):
        self.query = str(args.get("query", ""))[:200]

    def act_program(self, args):
        self.hub.features["apps"].act_open(args)

    def act_run(self, args):
        self.hub.command(str(args.get("text", "")))
        return "Sent."

    def act_window(self, args):
        for one in windows.listed():
            if one["title"] == args.get("title"):
                windows.activate(one["id"])
                return
        raise FeatureError("It is no longer there.")

    def act_copy(self, args):
        try:
            clipboard.write(str(args.get("text", "")))
        except clipboard.ClipboardError as error:
            raise FeatureError(str(error)) from error
        return "Copied."

    def act_web(self, args):
        import webbrowser

        webbrowser.open(f"https://duckduckgo.com/?q={quote_plus(self.query)}")
