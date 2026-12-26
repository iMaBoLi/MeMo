"""Find and start installed programs, by name or by what they do."""

import asyncio
import time

from memo.features.base import (
    Feature,
    FeatureError,
    button,
    field,
    form,
    heading,
    item,
    items,
)
from memo.features.knowledge import normalize
from memo.system import installed
from memo.tools.base import Args, Risk, Tool, obj

SHOWN = 30


class Launcher(Feature):
    id = "apps"
    title = "App launcher"
    summary = "Find and start your programs"

    def __init__(self, hub) -> None:
        super().__init__(hub)
        self._found: list[dict[str, str]] = []
        self._at = 0.0
        self.query = ""

    def apps(self) -> list[dict[str, str]]:
        if not self._found or time.monotonic() - self._at > 60:
            self._found, self._at = installed.scan(), time.monotonic()
        return self._found

    def _data(self):
        return self.store({"used": {}, "short": {}})

    def find(self, query: str) -> list[dict[str, str]]:
        """Best first: own shortcut, start of name, name, description; then often used."""
        data = self._data().load()
        words = normalize(query).split()
        short = data["short"].get(normalize(query).strip(), "")

        def score(app):
            name = normalize(app["name"])
            everything = f"{name} {normalize(app['about'])}"
            if app["name"] == short:
                return 4
            if not words:
                return 1
            if name.startswith(" ".join(words)):
                return 3
            if all(word in name for word in words):
                return 2
            return 1 if all(word in everything for word in words) else 0

        def used(app):
            return data["used"].get(app["name"], [0, 0])

        found = [app for app in self.apps() if score(app)]
        return sorted(found, key=lambda app: (-score(app), -used(app)[0], -used(app)[1]))

    def launch(self, name: str) -> str:
        found = self.find(name)
        if not found:
            raise FeatureError(f"No installed application matches '{name}'.")
        app = found[0]
        try:
            installed.launch(app)
        except (OSError, ValueError) as error:
            raise FeatureError(f"Could not start {app['name']}.") from error
        store = self._data()
        data = store.load()
        count = data["used"].get(app["name"], [0, 0])[0]
        data["used"][app["name"]] = [count + 1, int(time.time())]
        store.save(data)
        return f"Opened {app['name']}."

    def tools(self) -> list[Tool]:
        async def find_apps(args: Args) -> str:
            found = await asyncio.to_thread(self.find, args["query"])
            lines = [f"{app['name']}: {app['about'][:80]}" for app in found[:8]]
            return "\n".join(lines) or "No installed application matches."

        async def launch_app(args: Args) -> str:
            return await asyncio.to_thread(self.launch, args["name"])

        text = {"type": "string"}
        return [
            Tool("find_apps", "Search installed applications by name or purpose.",
                 obj(["query"], query=text), Risk.LOW, find_apps, parallel=True),
            # Any installed program, so it asks first, like other unknown programs.
            Tool("launch_app", "Start an installed application found by find_apps.",
                 obj(["name"], name=text), Risk.HIGH, launch_app),
        ]

    def page(self):
        data = self._data().load()
        names = {app["name"] for app in self.apps()}
        used = [(name, one) for name, one in data["used"].items() if name in names]
        recent = sorted(used, key=lambda one: -one[1][1])[:5]
        often = sorted(used, key=lambda one: -one[1][0])[:5]
        shelves = []
        for title, found in (("Recently used", recent), ("Used most", often)):
            if found:
                shelves += [heading(title), items(
                    [item(name, f"×{one[0]}", button("Open", "open", name=name))
                     for name, one in found], "")]
        return [
            *shelves,
            form("search", "Search", field("query", "Name or purpose", value=self.query)),
            items(
                [
                    item(app["name"], f"{app['about'][:90]}  {app['path']}".strip(),
                         button("Open", "open", name=app["name"]))
                    for app in self.find(self.query)[:SHOWN]
                ],
                "No program was found.",
            ),
            form("shortcut", "Add", field("word", "My shortcut word"),
                 field("name", "Program name")),
            items(
                [
                    item(word, name, button("Delete", "forget", word=word))
                    for word, name in data["short"].items()
                ],
                "No shortcuts yet.",
            ),
        ]

    def act_search(self, args):
        self.query = str(args.get("query", ""))[:100]

    def act_open(self, args):
        name = str(args.get("name"))
        if not any(app["name"] == name for app in self.apps()):
            raise FeatureError("It is no longer there.")
        self.launch(name)

    def act_shortcut(self, args):
        word = normalize(str(args.get("word", ""))).strip()[:40]
        found = self.find(str(args.get("name", "")))
        if not word or not args.get("name") or not found:
            raise FeatureError("Give a word and the name of an installed program.")
        store = self._data()
        data = store.load()
        data["short"][word] = found[0]["name"]
        store.save(data)

    def act_forget(self, args):
        store = self._data()
        data = store.load()
        data["short"].pop(str(args.get("word")), None)
        store.save(data)
