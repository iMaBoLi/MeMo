"""Mission control: what MeMo is doing and did, step by step, with replay."""

import logging
import time
import uuid
from datetime import datetime

from memo.core.audit import redact
from memo.features.base import (
    Feature,
    FeatureError,
    button,
    buttons,
    heading,
    image,
    item,
    items,
    note,
    text,
)
from memo.tools import control
from memo.tools.base import Risk, ToolError

log = logging.getLogger(__name__)

KEPT = 60
PICTURES = 5  # missions whose before and after pictures are held, in memory only
HIDDEN_ARGS = {"type_text": "text", "write_file": "content", "write_clipboard": "text"}


def safe_args(tool: str, args: dict) -> dict:
    """What is typed or written is counted, not kept: it may be a password."""
    found = redact(args)
    key = HIDDEN_ARGS.get(tool)
    if key in found:
        found = {**found, key: f"({len(str(args.get(key, '')))} characters)"}
    return found


def described(step: dict) -> str:
    return " ".join(str(value) for value in step["args"].values())[:200]


class Mission(Feature):
    id = "mission"
    title = "Mission control"
    summary = "Running and past tasks, step by step"
    group = "Agent"
    live = True

    def __init__(self, hub) -> None:
        super().__init__(hub)
        self.current: dict | None = None
        self.waiting_for = ""  # the tool that waits for approval
        self.pictures: dict[str, list[str]] = {}
        self.open = ""  # the mission whose steps are shown

    def _data(self):
        return self.store({"missions": [], "detailed": False, "pictures": False}, "missions")

    def missions(self) -> list[dict]:
        return self._data().load()["missions"]

    def _picture(self) -> str:
        if not self._data().load()["pictures"]:
            return ""
        try:
            return control.capture_url()
        except Exception:  # capture raises platform-specific errors
            log.debug("No picture", exc_info=True)
            return ""

    def observe(self, kind: str, data: dict) -> None:
        if kind == "mission":
            self.current = {
                "id": uuid.uuid4().hex,
                "command": redact(data["text"]),
                "started": datetime.now().isoformat(timespec="seconds"),
                "clock": time.monotonic(),
                "steps": [],
            }
            self.pictures[self.current["id"]] = [self._picture()]
        elif not self.current:
            return
        elif kind == "confirm":
            self.waiting_for = data.get("tool", "")
        elif kind == "confirm_closed":
            self.waiting_for = ""
        elif kind == "step":
            window = control.active_window().replace("\n", ": ")
            self.current["steps"].append(
                {**data, "args": safe_args(data["tool"], data["args"]), "window": window[:120]}
            )
        elif kind in ("reply", "error", "stopped"):
            self._finish(kind, redact(str(data.get("text", ""))))

    def _finish(self, kind: str, reply: str) -> None:
        mission, self.current, self.waiting_for = self.current, None, ""
        failed = kind == "error" or any(not step["ok"] for step in mission["steps"])
        mission["status"] = "Stopped" if kind == "stopped" else "Failed" if failed else "Done"
        mission["reply"] = reply[:2000]
        mission["seconds"] = round(time.monotonic() - mission.pop("clock"), 1)
        if mission["id"] in self.pictures:
            self.pictures[mission["id"]].append(self._picture())
        for old in list(self.pictures)[:-PICTURES]:
            del self.pictures[old]
        if not self.hub.features["insights"].recording():
            return
        store = self._data()
        data = store.load()
        data["missions"] = [mission, *data["missions"]][:KEPT]
        store.save(data)

    def step_items(self, mission: dict, detailed: bool) -> list[dict]:
        rows = []
        for number, step in enumerate(mission["steps"]):
            detail = described(step)
            if detailed:
                detail += "\n" + "\n".join(
                    part
                    for part in (step["reason"], step["window"], step["result"])
                    if part
                )
            tool = step["tool"].replace("_", " ")
            again = [button("Repeat step", "repeat", id=mission["id"], step=number)]
            rows.append(
                item(
                    f"{number + 1}. {tool} · {step['ms'] / 1000:.1f}s",
                    detail,
                    *(again if self._repeatable(step) else []),
                    badge="Done" if step["ok"] else "Failed",
                )
            )
        return rows

    def _repeatable(self, step: dict) -> bool:
        tool = self.hub.allowed_tools().get(step["tool"])
        if not tool or step["tool"] in HIDDEN_ARGS:
            return False
        try:
            return tool.risk_for(tool.validate(step["args"])) == Risk.LOW
        except ToolError:
            return False

    def page(self):
        data = self._data().load()
        detailed = data["detailed"]
        assistant = self.hub.controller._assistant
        blocks = [
            buttons(
                button("Simple view", "view", detailed=False)
                if detailed
                else button("Detailed view", "view", detailed=True),
                button("Stop keeping pictures", "keep_pictures", on=False)
                if data["pictures"]
                else button("Keep before and after pictures", "keep_pictures", on=True),
                button("Delete all", "clear", "Delete this?"),
            ),
            heading("Running now"),
        ]
        if self.current:
            state = "Waiting for your approval" if self.waiting_for else "Working"
            blocks.append(
                items(
                    [
                        item(
                            self.current["command"],
                            self.waiting_for.replace("_", " "),
                            button("Stop", "stop"),
                            badge=state,
                        )
                    ],
                    "",
                )
            )
            blocks.append(items(self.step_items(self.current, detailed), "No steps yet."))
        else:
            blocks.append(note("Nothing is running."))
            if assistant and assistant.resumable:
                blocks.append(buttons(button("Continue the stopped task", "resume")))
        queued = assistant.queued() if assistant else []
        if queued:
            blocks += [
                heading("Waiting"),
                items(
                    [item(one, "", button("Cancel", "cancel", text=one)) for one in queued], ""
                ),
            ]
        blocks.append(heading("Finished"))
        blocks.append(
            items(
                [
                    item(
                        one["command"],
                        f"{one['started'].replace('T', ' ')} · {one['seconds']}s\n{one['reply']}",
                        button("Details", "show", id=one["id"]),
                        button("Run again", "again", id=one["id"]),
                        badge=one["status"],
                    )
                    for one in data["missions"][:20]
                ],
                "No tasks yet.",
            )
        )
        shown = next((one for one in data["missions"] if one["id"] == self.open), None)
        if shown:
            blocks += [heading("Replay"), text(shown["command"])]
            before_after = self.pictures.get(shown["id"], [])
            for picture, caption in zip(before_after, ("Before", "After"), strict=False):
                if picture:
                    blocks.append(image(picture, caption))
            blocks.append(items(self.step_items(shown, True), "No steps yet."))
        return blocks

    def _mission(self, args) -> dict:
        found = next((one for one in self.missions() if one["id"] == args.get("id")), None)
        if not found:
            raise FeatureError("It is no longer there.")
        return found

    def act_show(self, args):
        self.open = self._mission(args)["id"]

    def act_again(self, args):
        # It goes through the model and the approvals again, like a new command.
        self.hub.command(self._mission(args)["command"])
        return "Sent."

    def act_repeat(self, args):
        step = self._mission(args)["steps"][int(args.get("step", 0))]
        if not self._repeatable(step):
            raise FeatureError("This step cannot be repeated on its own.")
        tool = self.hub.allowed_tools()[step["tool"]]
        return {"output": self.hub.run_tool(tool, tool.validate(step["args"]))}

    def act_stop(self, args):
        self.hub.controller.stop()

    def act_resume(self, args):
        self.hub.controller.resume()

    def act_cancel(self, args):
        if self.hub.controller._assistant:
            self.hub.controller._assistant.cancel_queued(str(args.get("text")))

    def _set(self, **values) -> None:
        store = self._data()
        store.save({**store.load(), **values})

    def act_view(self, args):
        self._set(detailed=bool(args.get("detailed")))

    def act_keep_pictures(self, args):
        self._set(pictures=bool(args.get("on")))
        self.pictures = {}

    def act_clear(self, args):
        self._set(missions=[])
        self.pictures, self.open = {}, ""
