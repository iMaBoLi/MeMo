"""The user's to-do list, with priorities and due dates, kept in a file."""

import json
import threading
import uuid
from datetime import date, datetime
from pathlib import Path
from typing import Any

from memo.core import atomic, dates
from memo.tools.base import Args, Risk, Tool, ToolError, obj

MAX_TASKS = 500
PRIORITIES = ("high", "normal", "low")
_lock = threading.Lock()


def _due(text: str) -> str:
    if not text:
        return ""
    if found := dates.parse(text, datetime.now()):
        return found.date().isoformat()
    raise ToolError("The due date was not understood. Write it as YYYY-MM-DD.")


def _order(task: dict[str, Any]) -> tuple:
    return task["done"], PRIORITIES.index(task["priority"]), task["due"] or "9999"


class Tasks:
    def __init__(self, path: Path) -> None:
        self._path = path

    def all(self) -> list[dict[str, Any]]:
        """Unfinished first, the most important and the soonest at the top."""
        try:
            found = json.loads(self._path.read_text(encoding="utf-8"))
        except FileNotFoundError:
            return []
        return sorted(found, key=_order)

    def _save(self, tasks: list[dict[str, Any]]) -> None:
        self._path.parent.mkdir(parents=True, exist_ok=True)
        atomic.write_text(self._path, json.dumps(tasks, ensure_ascii=False, indent=2))

    def add(self, title: str, priority: str = "normal", due: str = "") -> None:
        title = " ".join(title.split())[:300]
        if not title:
            raise ToolError("The task has no title.")
        if priority not in PRIORITIES:
            raise ToolError("The priority must be high, normal or low.")
        task = {"id": uuid.uuid4().hex, "title": title, "priority": priority, "due": _due(due)}
        with _lock:
            tasks = self.all()
            if len(tasks) >= MAX_TASKS:
                raise ToolError("There are too many tasks. Delete some first.")
            self._save([*tasks, {**task, "done": False, "reminded": ""}])

    def change(self, task_id: str, done: bool | None = None) -> str:
        """Mark a task done or not done; with done=None, delete it."""
        with _lock:
            tasks = self.all()
            task = next((one for one in tasks if one["id"] == task_id), None)
            if not task:
                raise ToolError("There is no such task.")
            if done is None:
                tasks.remove(task)
            else:
                task["done"] = done
            self._save(tasks)
            return task["title"]

    def to_remind(self, today: date) -> list[str]:
        """Tasks that are due or late and were not mentioned yet today."""
        day = today.isoformat()
        with _lock:
            tasks = self.all()
            found = [
                task
                for task in tasks
                if not task["done"] and task["due"] and task["due"] <= day != task["reminded"]
            ]
            for task in found:
                task["reminded"] = day
            if found:
                self._save(tasks)
            return [task["title"] for task in found]

    def tools(self) -> list[Tool]:
        def numbered() -> list[dict[str, Any]]:
            return [task for task in self.all() if not task["done"]]

        async def add_task(args: Args) -> str:
            self.add(args["title"], args.get("priority", "normal"), args.get("due", ""))
            return "Added the task."

        async def list_tasks(args: Args) -> str:
            today = date.today().isoformat()
            lines = []
            for number, task in enumerate(numbered(), 1):
                due = ""
                if task["due"]:
                    day = date.fromisoformat(task["due"])
                    due = f", due {task['due']} ({dates.spoken_date(day)})"
                late = " (overdue)" if task["due"] and task["due"] < today else ""
                lines.append(f"{number}. {task['title']} [{task['priority']}{due}]{late}")
            return "\n".join(lines) or "There are no unfinished tasks."

        async def finish_task(args: Args) -> str:
            tasks = numbered()
            if args["number"] > len(tasks):
                raise ToolError("There is no task with that number.")
            return f"Done: {self.change(tasks[args['number'] - 1]['id'], True)}"

        async def task(args: Args) -> str:
            action = args["action"]
            if action == "list":
                return await list_tasks(args)
            if action == "done":
                if "number" not in args:
                    raise ToolError("Give the number of the task.")
                return await finish_task(args)
            return await add_task({"title": "", **args})

        text = {"type": "string"}
        return [
            Tool(
                "task",
                "Add a to-do item (due: the day words as the user said them), list the "
                "unfinished ones, or mark one done by its number.",
                obj(
                    ["action"],
                    action={"type": "string", "enum": ["add", "list", "done"]},
                    title=text,
                    priority={"type": "string", "enum": list(PRIORITIES)},
                    due=text,
                    number={"type": "integer", "minimum": 1},
                ),
                Risk.LOW,
                task,
            ),
        ]
