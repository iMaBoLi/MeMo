"""Projects with their tasks and how far along each one is."""

from datetime import date

from memo.features.base import (
    Feature,
    FeatureError,
    button,
    chart,
    field,
    form,
    heading,
    item,
    items,
)
from memo.tools.base import Args, Risk, Tool, obj


class Projects(Feature):
    id = "projects"
    title = "Projects"
    summary = "Tasks by project, with progress and late work"

    def _data(self):
        return self.store([])

    def progress(self, project: dict) -> int:
        steps = project["steps"]
        return round(sum(s["percent"] for s in steps) / len(steps)) if steps else 0

    def add(self, name: str) -> None:
        name = " ".join(name.split())[:80]
        store = self._data()
        found = store.load()
        if not name or any(p["name"].lower() == name.lower() for p in found):
            raise FeatureError("Give a new name.")
        store.save([*found, {"name": name, "steps": []}])

    def _edit(self, name: str, change) -> None:
        store = self._data()
        with store.lock:
            found = store.load()
            project = next((p for p in found if p["name"].lower() == name.strip().lower()), None)
            if not project:
                raise FeatureError("There is no such project.")
            change(found, project)
            store.save(found)

    def add_step(self, name: str, title: str, due: str = "") -> None:
        if not title.strip():
            raise FeatureError("The task has no title.")
        if due:
            date.fromisoformat(due)
        step = {"title": title.strip()[:200], "due": due, "percent": 0}
        self._edit(name, lambda _, project: project["steps"].append(step))

    def set_percent(self, name: str, number: int, percent: int) -> None:
        def change(_, project):
            if not 0 <= number < len(project["steps"]):
                raise FeatureError("There is no such task.")
            project["steps"][number]["percent"] = max(0, min(100, percent))

        self._edit(name, change)

    def late(self) -> list[tuple[str, str]]:
        today = date.today().isoformat()
        return [(p["name"], s["title"]) for p in self._data().load() for s in p["steps"]
                if s["due"] and s["due"] < today and s["percent"] < 100]

    def tools(self) -> list[Tool]:
        async def report(args: Args) -> str:
            lines = [f"{p['name']}: {self.progress(p)}% — " + "; ".join(
                f"{n}. {s['title']} {s['percent']}% {s['due']}"
                for n, s in enumerate(p["steps"], 1)) for p in self._data().load()]
            return "\n".join(lines) or "There are no projects."

        async def update(args: Args) -> str:
            name = args["project"]
            if not any(p["name"].lower() == name.lower() for p in self._data().load()):
                self.add(name)
            if "task" in args:
                self.add_step(name, args["task"], args.get("due", ""))
            if "number" in args:
                self.set_percent(name, args["number"] - 1, args.get("percent", 100))
            return "Updated the project."

        word = {"type": "string"}
        return [
            Tool("project_report", "Projects, their tasks and progress.", obj(), Risk.LOW,
                 report, parallel=True),
            Tool("update_project", "Create a project, add a task to it (due as YYYY-MM-DD), "
                 "or set the percent done of task number n.",
                 obj(["project"], project=word, task=word, due=word,
                     number={"type": "integer", "minimum": 1},
                     percent={"type": "integer", "minimum": 0, "maximum": 100}),
                 Risk.LOW, update),
        ]

    def page(self):
        found = self._data().load()
        blocks = [form("create", "Add", field("name", "New project"))]
        if found:
            blocks.append(chart("Progress (%)",
                                [[p["name"][:14], self.progress(p)] for p in found]))
        today = date.today().isoformat()
        for project in found:
            name = project["name"]
            blocks += [
                heading(name),
                items([item(s["title"], f"{s['percent']}% {s['due']}",
                            button("+25%", "advance", project=name, number=n),
                            button("Done", "finish", project=name, number=n),
                            badge="Overdue" if s["due"] and s["due"] < today
                            and s["percent"] < 100 else "")
                       for n, s in enumerate(project["steps"])], "No tasks yet."),
                form("step", "Add", field("title", "Task"), field("due", "Due date", "date"),
                     project=name),
                {"type": "buttons", "buttons": [
                    button("Delete the project", "drop", "Delete this?", project=name)]},
            ]
        return blocks

    def act_create(self, args):
        self.add(str(args.get("name", "")))

    def act_step(self, args):
        self.add_step(str(args["project"]), str(args.get("title", "")), str(args.get("due", "")))

    def act_advance(self, args):
        for project in self._data().load():
            if project["name"] == args["project"]:
                done = project["steps"][args["number"]]["percent"]
                self.set_percent(project["name"], args["number"], done + 25)

    def act_finish(self, args):
        self.set_percent(str(args["project"]), int(args["number"]), 100)

    def act_drop(self, args):
        self._edit(str(args["project"]), lambda found, project: found.remove(project))
