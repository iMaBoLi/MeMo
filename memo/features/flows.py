"""Workflows and the user's own command language.

A workflow is a list of ordinary commands. Each one goes through the model and the
approvals like a command the user typed; the next is sent when it has finished.
A workflow may have a phrase with {variables}, and conditions on its steps.
"""

import logging
import os
import re
import uuid
from datetime import datetime

from memo.core.audit import redact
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
    text,
)
from memo.features.knowledge import normalize
from memo.settings import permissions
from memo.tools import control, risk
from memo.tools.base import Args, Risk, Tool, obj

log = logging.getLogger(__name__)

WHEN = [
    ("always", "Always"),
    ("ok", "Only if the step before worked"),
    ("failed", "Only if the step before failed"),
    ("equals", "Only if the value equals"),
    ("differs", "Only if the value differs"),
    ("contains", "Only if the value contains"),
    ("time", "Only between these hours"),
    ("exists", "Only if this file exists"),
    ("window", "Only if this window is in front"),
]
VARIABLE = re.compile(r"\{(\w{1,20})\}")
MAX_STEPS = 20


def fill(template: str, values: dict[str, str]) -> str:
    return VARIABLE.sub(lambda found: values.get(found[1], found[0]), template)


def match(phrase: str, sentence: str) -> dict[str, str] | None:
    """The values of the {variables} when the sentence says the phrase."""
    pattern = ""
    for number, part in enumerate(VARIABLE.split(phrase.strip())):
        if number % 2:
            pattern += f"(?P<{part}>.+?)"
        else:
            pattern += r"\s*".join(re.escape(word) for word in normalize(part).split(" "))
    said = normalize(sentence).strip().rstrip(".!?؟،")
    try:
        found = re.fullmatch(pattern, said)
    except re.error:  # the same variable twice
        return None
    if not found:
        return None
    return {name: value.strip() for name, value in found.groupdict().items()}


def holds(step: dict, values: dict[str, str], last_ok: bool, window: str, now: datetime) -> bool:
    when = step.get("when", "always")
    left, right = fill(step.get("left", ""), values), fill(step.get("right", ""), values)
    if when == "ok":
        return last_ok
    if when == "failed":
        return not last_ok
    if when == "equals":
        return normalize(left).strip() == normalize(right).strip()
    if when == "differs":
        return normalize(left).strip() != normalize(right).strip()
    if when == "contains":
        return normalize(right).strip() in normalize(left)
    if when == "time":
        start, _, end = right.partition("-")
        clock = f"{now:%H:%M}"
        start, end = start.strip().zfill(5), end.strip().zfill(5)
        return start <= clock < end if start <= end else clock >= start or clock < end
    if when == "exists":
        return os.path.exists(os.path.expanduser(right.strip()))
    if when == "window":
        return right.strip().lower() in window.lower()
    return True


class Runner:
    """Sends the steps of one run, each when the one before it has finished."""

    def __init__(self, hub) -> None:
        self.hub = hub
        self.run: dict | None = None
        self.last: dict | None = None

    def start(self, name: str, steps: list[dict], values: dict[str, str], groups=()) -> None:
        if self.run:
            raise FeatureError("A workflow is already running.")
        self.run = {
            "name": name, "steps": steps, "values": values, "groups": list(groups),
            "next": 0, "ok": True, "sent": "", "started": False, "log": [],
        }

    def stop(self, status: str = "Stopped") -> None:
        if self.run:
            self.run["status"] = status
            self.last, self.run = self.run, None

    def tick(self) -> None:
        run = self.run
        assistant = self.hub.controller._assistant
        if not run or run["sent"] or not assistant or not assistant.idle:
            return
        while run["next"] < len(run["steps"]):
            step = run["steps"][run["next"]]
            run["next"] += 1
            window = control.active_window() if step.get("when") == "window" else ""
            command = fill(step["command"], run["values"])
            if holds(step, run["values"], run["ok"], window, datetime.now()):
                run["sent"], run["started"] = command, False
                self.hub.command(command)
                return
            run["log"].append([command, "Skipped"])
        self.stop("Done" if all(state != "Failed" for _, state in run["log"]) else "Failed")

    def observe(self, kind: str, data: dict) -> None:
        run = self.run
        if not run:
            return
        if kind == "stopped":
            self.stop()
        elif kind == "mission" and data.get("text") == run["sent"]:
            run["started"], run["ok"] = True, True
        elif run["started"] and kind == "step" and not data.get("ok"):
            run["ok"] = False
        elif run["started"] and kind in ("reply", "error"):
            run["ok"] = run["ok"] and kind == "reply"
            run["log"].append([run["sent"], "Done" if run["ok"] else "Failed"])
            run["sent"], run["started"] = "", False


class Workflows(Feature):
    id = "workflows"
    title = "Workflows and my commands"
    summary = "Chain commands, add conditions, and say them in your own words"
    group = "Automation"
    live = True

    def __init__(self, hub) -> None:
        super().__init__(hub)
        self.runner = Runner(hub)
        self.editing = ""

    def data(self):
        return self.store([], "workflows")

    def find(self, key: str) -> dict:
        for flow in self.data().load():
            if key in (flow["id"], flow["name"]):
                return flow
        raise FeatureError("It is no longer there.")

    def shown(self, flow: dict, values: dict[str, str]) -> list[str]:
        return [fill(step["command"], values) for step in flow["steps"]]

    def sensitive(self, flow: dict, values: dict[str, str]) -> bool:
        return flow.get("confirm") or any(
            risk.CRITICAL.search(line) or risk.COMMANDS.search(line)
            for line in self.shown(flow, values)
        )

    def routine(self, sentence: str) -> list[tuple[str, Args]]:
        """What the assistant runs when the sentence is one of the user's phrases."""
        for flow in self.data().load():
            if not flow.get("phrase") or not flow["steps"]:
                continue
            values = match(flow["phrase"], sentence)
            if values is not None:
                args = {
                    "name": flow["name"],
                    "values": [f"{key}={value}" for key, value in values.items()],
                    "steps": self.shown(flow, values),
                }
                return [("run_workflow", args)]
        return []

    def launch(self, key: str, values: dict[str, str]) -> None:
        flow = self.find(key)
        needed = {name for step in flow["steps"] for name in VARIABLE.findall(step["command"])}
        if missing := sorted(needed - set(values)):
            raise FeatureError(f"Give a value for: {', '.join(missing)}")
        if not flow["steps"]:
            raise FeatureError("It has no steps yet.")
        self.runner.start(flow["name"], flow["steps"], values, flow.get("groups", ()))

    def tools(self) -> list[Tool]:
        def values_of(args: Args) -> dict[str, str]:
            pairs = (one.partition("=") for one in args.get("values", []))
            return {key.strip(): value.strip() for key, _, value in pairs}

        def level(args: Args) -> Risk:
            try:
                flow = self.find(args["name"])
            except FeatureError:
                return Risk.LOW
            return Risk.HIGH if self.sensitive(flow, values_of(args)) else Risk.LOW

        async def run_workflow(args: Args) -> str:
            flow = self.find(args["name"])
            # The steps are what the user saw in the question; they must be the real ones.
            if "steps" in args and args["steps"] != self.shown(flow, values_of(args)):
                raise FeatureError("The workflow changed. Run it again.")
            self.launch(args["name"], values_of(args))
            return f"Started '{flow['name']}'; its steps run one after another."

        strings = {"type": "array", "items": {"type": "string"}}
        return [
            Tool(
                "run_workflow",
                "Start one of the user's saved workflows by name. values are name=value.",
                obj(["name"], name={"type": "string"}, values=strings, steps=strings),
                level,
                run_workflow,
            )
        ]

    def limits(self) -> dict[str, str]:
        """A workflow limited to some permissions gets no others while it runs."""
        run = self.runner.run
        if not run or not run["groups"]:
            return {}
        return {
            group.id: "off" for group in permissions.GROUPS if group.id not in run["groups"]
        }

    def tick(self) -> None:
        self.runner.tick()

    def observe(self, kind: str, data: dict) -> None:
        self.runner.observe(kind, data)

    def add(self, name: str, phrase: str, commands: list[str], **more) -> dict:
        name = name.strip()[:60]
        if not name:
            raise FeatureError("Give it a name.")
        flows = self.data().load()
        if any(one["name"] == name for one in flows):
            raise FeatureError("That name is already used.")
        steps = [
            {"command": line.strip()[:500], "when": "always"} for line in commands if line.strip()
        ]
        flow = {"id": uuid.uuid4().hex, "name": name, "phrase": phrase.strip()[:120],
                "steps": steps[:MAX_STEPS], **more}
        self.data().save([*flows, flow])
        return flow

    def _change(self, key: str, change) -> None:
        flows = self.data().load()
        for flow in flows:
            if flow["id"] == key:
                change(flow)
                return self.data().save(flows)
        raise FeatureError("It is no longer there.")

    def page(self):
        flows = self.data().load()
        blocks = []
        run = self.runner.run or self.runner.last
        if run:
            lines = [f"{state}: {command}" for command, state in run["log"]]
            if run["sent"]:
                lines.append(f"▶ {run['sent']}")
            blocks += [
                heading("Running now" if self.runner.run else "Last run"),
                text(f"{run['name']}\n" + "\n".join(lines)),
            ]
            if self.runner.run:
                blocks.append(buttons(button("Stop", "halt")))
        editing = next((one for one in flows if one["id"] == self.editing), None)
        if editing:
            blocks += [
                heading("Edit"),
                form(
                    "rename", "Save",
                    field("name", "Name", value=editing["name"]),
                    field("phrase", "What you say, with {variables}", value=editing["phrase"]),
                    field(
                        "confirm", "Always ask before running", "check",
                        editing.get("confirm", False),
                    ),
                ),
            ]
            rows = []
            for number, step in enumerate(editing["steps"]):
                condition = dict(WHEN)[step["when"]]
                detail = " ".join(filter(None, (step.get("left"), step.get("right"))))
                rows.append(
                    item(
                        f"{number + 1}. {step['command']}",
                        detail,
                        button("Up", "move", number=number),
                        button("Delete", "drop", number=number),
                        badge=condition,
                    )
                )
            blocks += [
                items(rows, "No steps yet."),
                form(
                    "step", "Add step",
                    field("command", "Command"),
                    field("when", "Run it", "select", "always", WHEN),
                    field("left", "Value (for example {name})"),
                    field("right", "Compare with"),
                ),
                buttons(button("Close", "edit", id="")),
            ]
        blocks += [
            heading("Saved"),
            items(
                [
                    item(
                        flow["name"],
                        f"“{flow['phrase']}” · " * bool(flow["phrase"])
                        + " → ".join(step["command"] for step in flow["steps"])[:200],
                        button("Run", "start", id=flow["id"]),
                        button("Edit", "edit", id=flow["id"]),
                        button("Delete", "delete", "Delete this?", id=flow["id"]),
                    )
                    for flow in flows
                ],
                "No workflows yet.",
            ),
            form(
                "create", "Create",
                field("name", "Name"),
                field("phrase", "What you say, with {variables}"),
                field("steps", "Commands, one per line", "textarea"),
            ),
            form(
                "start_with", "Run with values",
                field("name", "Name"),
                field("values", "Values, one name=value per line", "textarea"),
            ),
            note("Every step is an ordinary command: risky actions still ask you first."),
        ]
        return blocks

    def act_create(self, args):
        flow = self.add(
            str(args.get("name", "")), str(args.get("phrase", "")),
            str(args.get("steps", "")).splitlines(),
        )
        self.editing = flow["id"]
        return "Saved."

    def act_edit(self, args):
        self.editing = str(args.get("id", ""))

    def act_rename(self, args):
        def change(flow):
            flow["name"] = str(args.get("name", "")).strip()[:60] or flow["name"]
            flow["phrase"] = str(args.get("phrase", "")).strip()[:120]
            flow["confirm"] = args.get("confirm") is True

        self._change(self.editing, change)
        return "Saved."

    def act_step(self, args):
        command = str(args.get("command", "")).strip()[:500]
        when = str(args.get("when", "always"))
        if not command or when not in dict(WHEN):
            raise FeatureError("Write the command.")

        def change(flow):
            if len(flow["steps"]) >= MAX_STEPS:
                raise FeatureError("There are too many steps.")
            flow["steps"].append(
                {"command": command, "when": when, "left": str(args.get("left", ""))[:200],
                 "right": str(args.get("right", ""))[:200]}
            )

        self._change(self.editing, change)

    def act_move(self, args):
        number = int(args["number"])

        def change(flow):
            if 0 < number < len(flow["steps"]):
                steps = flow["steps"]
                steps[number - 1], steps[number] = steps[number], steps[number - 1]

        self._change(self.editing, change)

    def act_drop(self, args):
        self._change(self.editing, lambda flow: flow["steps"].pop(int(args["number"])))

    def act_delete(self, args):
        self.data().save([one for one in self.data().load() if one["id"] != args.get("id")])

    def act_start(self, args):
        self.launch(str(args.get("id")), {})
        return "Started."

    def act_start_with(self, args):
        pairs = (line.partition("=") for line in str(args.get("values", "")).splitlines())
        values = {key.strip(): redact(value.strip()) for key, _, value in pairs if key.strip()}
        self.launch(str(args.get("name", "")).strip(), values)
        return "Started."

    def act_halt(self, args):
        self.runner.stop()
        self.hub.controller.stop()
