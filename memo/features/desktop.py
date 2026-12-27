"""The desktop companions: the floating orb or character, the live HUD and widgets.

This is their logic only: what MeMo is doing, what each one shows and where it
sits. memo/system/overlays.py turns it into windows.
"""

import shutil
import subprocess
import sys
import threading
import time
import uuid
from datetime import date, datetime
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
from memo.system import resources, windows
from memo.tools import control
from memo.tools.base import ToolError
from memo.tools.notes import note_tools
from memo.tools.reminders import Reminders

# How the assistant on the desktop looks: a glowing orb, or a character with a face.
LOOKS = ("orb", "robot", "cat", "ghost")
# What the character says, per personality; the replies themselves are not changed.
MOODS = {
    "calm": {"success": "Done.", "error": "That did not work.", "waiting": "Your turn."},
    "cheerful": {"success": "Yay, all done!", "error": "Oops, let us try again.",
                 "waiting": "I need your OK!"},
    "brief": {"success": "✓", "error": "✗", "waiting": "?"},
}
HUD_FIELDS = {
    "state": "What MeMo is doing",
    "cpu": "Processor",
    "ram": "RAM",
    "gpu": "Graphics card",
    "microphone": "Microphone",
    "model": "Active model",
    "tasks": "Waiting tasks",
    "reminders": "Coming reminders",
}
WIDGETS = {
    "clock": "Clock and calendar",
    "notes": "Quick notes",
    "tasks": "Tasks and reminders",
    "system": "System status",
    "status": "MeMo status",
}
CUSTOM_KINDS = ("text", "commands", "countdown")
# name -> x, y, width, height
PLACES = {
    "orb": (40, 400, 120, 120),
    "hud": (40, 40, 260, 250),
    "clock": (340, 40, 240, 270),
    "notes": (600, 40, 260, 240),
    "tasks": (340, 330, 260, 260),
    "system": (600, 300, 240, 170),
    "status": (600, 490, 240, 150),
    "pill": (820, 8, 300, 46),  # the always-on status box; centred until it is dragged
}
CUSTOM_PLACE = (880, 40, 240, 180)
MAX_CUSTOM = 8
FLASH_SECONDS = 4.0
BUBBLE_SECONDS = 12.0
BUBBLE_TEXT = 280


class Gpu:
    """Use of the graphics card in percent and its memory in bytes; {} when unknown."""

    def __init__(self) -> None:
        self._at, self._found, self._lock = 0.0, {}, threading.Lock()

    def read(self) -> dict:
        with self._lock:
            if time.monotonic() - self._at > 3:
                self._at, self._found = time.monotonic(), self._measure()
            return self._found

    def _measure(self) -> dict:
        if program := shutil.which("nvidia-smi"):
            try:
                out = subprocess.run(
                    [program, "--query-gpu=utilization.gpu,memory.used,memory.total",
                     "--format=csv,noheader,nounits"], capture_output=True, text=True,
                    timeout=5, check=True,
                    creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)).stdout
                use, used, total = (float(one) for one in out.splitlines()[0].split(","))
                return {"use": use, "used": used * 2**20, "total": total * 2**20}
            except (OSError, subprocess.SubprocessError, ValueError, IndexError):
                return {}
        if sys.platform == "linux":  # AMD cards report through sysfs
            for card in Path("/sys/class/drm").glob("card?/device"):
                try:
                    use = float((card / "gpu_busy_percent").read_text())
                    used = float((card / "mem_info_vram_used").read_text())
                    total = float((card / "mem_info_vram_total").read_text())
                    return {"use": use, "used": used, "total": total}
                except (OSError, ValueError):
                    continue
        return {}


def days_left(until: str) -> int | None:
    try:
        return (date.fromisoformat(until) - date.today()).days
    except ValueError:
        return None


class Desktop(Feature):
    id = "desktop"
    title = "Desktop companions"
    summary = "A floating assistant, a live panel and widgets on your desktop"
    group = "System"

    def __init__(self, hub) -> None:
        super().__init__(hub)
        self.meter = resources.Meter()
        self.gpu = Gpu()
        self._state, self._until = "idle", 0.0
        self.task = ""  # the command being worked on
        self.step = ""  # the tool in use
        self.reply, self._reply_until = "", 0.0
        self.confirm: dict = {}
        self._screen: int | None = None
        self._model = (-10.0, "")  # (when it was read, its name)

    def data(self):
        return self.store({}, "desktop")

    def settings(self) -> dict:
        saved = self.data().load()
        return {"look": "orb", "mood": "calm", "character": True, "motion": True,
                "hide_fullscreen": True, "fields": list(HUD_FIELDS), "custom": [],
                "items": {}, **saved}

    def change(self, **values) -> dict:
        store = self.data()
        with store.lock:
            found = {**store.load(), **values}
            store.save(found)
        return found

    # What MeMo is doing.

    def state(self) -> str:
        if self._state in ("success", "error", "listening") and time.monotonic() > self._until:
            self._state = "idle"
        return self._state

    def _set(self, state: str, seconds: float = FLASH_SECONDS) -> None:
        self._state, self._until = state, time.monotonic() + seconds

    def say(self, text: str) -> None:
        """Show a short answer in the speech bubble."""
        text = " ".join(str(text).split())
        self.reply = text if len(text) <= BUBBLE_TEXT else text[:BUBBLE_TEXT - 1] + "…"
        self._reply_until = time.monotonic() + BUBBLE_SECONDS

    def bubble(self) -> str:
        return self.reply if time.monotonic() < self._reply_until else ""

    def observe(self, kind, data) -> None:
        if kind in ("wake", "partial"):
            self._set("listening")
        elif kind == "transcript":
            self.task = str(data.get("text", ""))[:120]
        elif kind == "busy":
            self._state, self.step = "thinking", ""
        elif kind == "action":
            self._state, self.step = "working", str(data.get("tool", "")).replace("_", " ")
        elif kind == "confirm":
            self._state = "waiting"
            self.confirm = {"id": data.get("id"), "tool": str(data.get("tool", ""))
                            .replace("_", " "), "risk": data.get("risk")}
        elif kind == "confirm_closed":
            self.confirm = {}
            if self._state == "waiting":
                self._state = "working"
        elif kind in ("reply", "done"):
            self._set("success")
            self.say(data.get("text", ""))
            self.task = self.step = ""
        elif kind == "error":
            self._set("error")
            self.say(data.get("text", ""))
            self.task = self.step = ""
        elif kind == "reminder":
            self.say(data.get("text", ""))
        elif kind in ("idle", "stopped"):
            self._state, self.task, self.step, self.confirm = "idle", "", "", {}

    # The windows that should be open.

    def place(self, name: str) -> dict:
        x, y, width, height = PLACES.get(name, CUSTOM_PLACE)
        saved = self.settings()["items"].get(name, {})
        if name == "pill" and "x" not in saved:
            x = self._centred(width, x)
        return {"on": False, "x": x, "y": y, "width": width, "height": height, "opacity": 95,
                **saved}

    def _centred(self, width: int, otherwise: int) -> int:
        """The left edge that puts a window in the middle of the first screen."""
        if self._screen is None:  # asked for a few times a second: looked up once
            try:
                self._screen = control.monitors()[0]["width"]
            except Exception:  # mss raises platform-specific errors
                return otherwise
        return max(0, (self._screen - width) // 2)

    def names(self) -> list[str]:
        return ["orb", "hud", "pill", *WIDGETS, *(one["id"] for one in self.settings()["custom"])]

    def update(self, name: str, **values) -> dict:
        if name not in self.names():
            raise FeatureError("That does not exist.")
        limits = {"x": (-10000, 20000), "y": (-10000, 20000), "width": (80, 900),
                  "height": (60, 900), "opacity": (20, 100)}
        place = self.place(name)
        for key, value in values.items():
            if key == "on":
                place["on"] = bool(value)
            elif key in limits:
                try:
                    low, high = limits[key]
                    place[key] = max(low, min(high, int(float(value))))
                except (ValueError, TypeError):
                    pass
        self.change(items={**self.settings()["items"], name: place})
        return place

    def toggle(self, name: str) -> None:
        self.update(name, on=not self.place(name)["on"])

    def windows(self) -> dict[str, dict]:
        """name -> place, for every window that should be on the desktop now."""
        found = {name: place for name in self.names() if (place := self.place(name))["on"]}
        if self.settings()["hide_fullscreen"] and found and windows.fullscreen_active():
            found = {}
        # The status box stays, also above full-screen programs.
        if self.hub.controller._prefs.get("STATUS_BAR") == "on":
            found["pill"] = self.place("pill")
        return found

    # What each window shows.

    def reminders(self) -> list[dict]:
        try:
            waiting = Reminders(self.hub.data_dir / "data" / "reminders.json").waiting()
        except (OSError, ValueError):
            return []
        return [{"text": one["text"],
                 "at": datetime.fromtimestamp(one["at"]).strftime("%H:%M")} for one in waiting[:5]]

    def tasks(self) -> list[dict]:
        return [{"id": one["id"], "title": one["title"], "due": one.get("due", "")}
                for one in self.hub.controller.tasks() if not one.get("done")][:8]

    def notes(self) -> list[str]:
        try:
            lines = (self.hub.data_dir / "data" / "notes.txt").read_text("utf-8").splitlines()
        except (OSError, UnicodeDecodeError):
            return []
        return lines[-6:][::-1]

    def system(self) -> dict:
        found = self.meter.read(self.hub.data_dir)
        gpu = self.gpu.read()
        total = found["memory_total"]
        return {
            "cpu": found["cpu"],
            "ram": round(found["memory_used"] / total * 100) if total else None,
            "gpu": round(gpu["use"]) if gpu else None,
            "vram": round(gpu["used"] / gpu["total"] * 100) if gpu.get("total") else None,
        }

    def status(self) -> dict:
        controller = self.hub.controller
        read, model = self._model
        if time.monotonic() - read > 10:  # a whole settings load: not twice a second
            try:
                model = controller.dashboard()["model"]
            except (KeyError, OSError, ValueError):
                model = ""
            self._model = (time.monotonic(), model)
        return {
            "phase": controller._phase,
            "state": self.state(),
            "model": model,
            "microphone": controller.listening and controller._microphone is not None,
            "level": controller._microphone.level if controller._microphone else 0.0,
        }

    def window_view(self, name: str) -> dict:
        """Everything the window called name draws, asked about twice a second."""
        settings = self.settings()
        place = self.place(name)
        state = self.state()
        found = {
            "name": name,
            "state": state,
            "opacity": place["opacity"],
            "motion": settings["motion"],
            "prefs": self.hub.controller._prefs,
            "look": self.hub.features["appearance"].look(),
        }
        if name == "orb":
            mood = MOODS.get(settings["mood"], MOODS["calm"])
            found.update(
                look=settings["look"] if settings["character"] else "orb",
                bubble=self.bubble(), says=mood.get(state, ""), confirm=self.confirm,
                level=self.status()["level"], task=self.task, step=self.step)
        elif name == "hud":
            found.update(fields=settings["fields"], status=self.status(), system=self.system(),
                         task=self.task, step=self.step, tasks=self.tasks(),
                         reminders=self.reminders())
        elif name == "notes":
            found["notes"] = self.notes()
        elif name == "tasks":
            found.update(tasks=self.tasks(), reminders=self.reminders())
        elif name == "system":
            found["system"] = self.system()
        elif name in ("status", "pill"):
            found.update(status=self.status(), task=self.task, step=self.step)
        else:
            custom = next((one for one in settings["custom"] if one["id"] == name), None)
            if custom:
                found["custom"] = {**custom, "days": days_left(custom["content"])}
        return found

    def window_act(self, name: str, action: str, value: str = "") -> str:
        """What a click inside one of the windows does. Returns what to show, if anything."""
        controller = self.hub.controller
        value = str(value)[:2000]
        if action == "command" and value.strip():
            if controller._phase != "ready":
                return "MeMo is not ready yet."
            controller.command(value)
        elif action == "stop":
            controller.stop()
        elif action == "listen":
            controller.listen(not controller.listening)
        elif action in ("approve", "deny") and self.confirm:
            # A critical action is approved in MeMo's window, where its details are shown.
            if action == "approve" and self.confirm.get("risk") != "medium":
                controller.on_attention()
                return "Approve this one in the MeMo window."
            controller.answer(str(self.confirm["id"]), action == "approve")
        elif action == "open":
            controller.on_attention()
        elif action == "hide":
            if name == "pill":
                controller.set_preference("STATUS_BAR", "off")
            else:
                self.update(name, on=False)
        elif action == "note" and value.strip():
            add = note_tools(self.hub.data_dir / "data" / "notes.txt")[0]
            try:
                self.hub.run_tool(add, {"text": value})
            except ToolError as error:
                return str(error)
        elif action == "task" and value.strip():
            return controller.add_task(value, "normal", "")
        elif action == "done":
            controller.change_task(value, True)
        return ""

    # The page in the Toolbox.

    def page(self):
        settings = self.settings()
        rows = []
        custom = {one["id"]: one["title"] for one in settings["custom"]}
        names = {"orb": "Floating assistant", "hud": "Live panel", **WIDGETS, **custom}
        for name, title in names.items():
            place = self.place(name)
            rows.append(form(
                "place", "Save",
                field("on", title, "check", place["on"]),
                field("width", "Width", "number", place["width"]),
                field("height", "Height", "number", place["height"]),
                field("opacity", "Opacity (%)", "number", place["opacity"]),
                name=name))
        return [
            note("Each one can be dragged anywhere and keeps its place. Click the floating "
                 "assistant to type a command."),
            heading("Character"),
            form("character", "Save",
                 field("character", "Show a character", "check", settings["character"]),
                 field("look", "Appearance", "select", settings["look"], list(LOOKS)),
                 field("mood", "Personality", "select", settings["mood"], list(MOODS)),
                 field("motion", "Animations", "check", settings["motion"]),
                 field("hide_fullscreen", "Hide while a program is full screen", "check",
                       settings["hide_fullscreen"])),
            heading("What the live panel shows"),
            form("fields", "Save", *[field(key, label, "check", key in settings["fields"])
                                     for key, label in HUD_FIELDS.items()]),
            heading("On the desktop"),
            *rows,
            heading("Your own widgets"),
            form("add", "Add",
                 field("title", "Name"),
                 field("kind", "Kind", "select", "text", list(CUSTOM_KINDS)),
                 field("content", "Text, one command per line, or a date like 2027-03-21",
                       "textarea")),
            items([item(one["title"], one["content"][:200],
                        button("Delete", "remove", "Delete this?", id=one["id"]))
                   for one in settings["custom"]], "No widgets of your own yet."),
            buttons(button("Hide everything", "clear")),
        ]

    def act_place(self, args):
        self.update(str(args.get("name")), **{key: args[key] for key in
                    ("on", "width", "height", "opacity") if key in args})
        return "Saved."

    def act_character(self, args):
        self.change(
            character=args.get("character") is True,
            look=args["look"] if args.get("look") in LOOKS else "orb",
            mood=args["mood"] if args.get("mood") in MOODS else "calm",
            motion=args.get("motion") is True,
            hide_fullscreen=args.get("hide_fullscreen") is True)
        return "Saved."

    def act_fields(self, args):
        self.change(fields=[key for key in HUD_FIELDS if args.get(key) is True])
        return "Saved."

    def act_add(self, args):
        title = str(args.get("title", "")).strip()[:40]
        kind = args.get("kind")
        content = str(args.get("content", "")).strip()[:1000]
        if not title or not content or kind not in CUSTOM_KINDS:
            raise FeatureError("Give a name and the content.")
        if kind == "countdown" and days_left(content) is None:
            raise FeatureError("Write the date like 2027-03-21.")
        custom = self.settings()["custom"]
        if len(custom) >= MAX_CUSTOM:
            raise FeatureError("There are too many widgets.")
        key = f"custom-{uuid.uuid4().hex[:8]}"
        self.change(custom=[*custom, {"id": key, "title": title, "kind": kind,
                                      "content": content}])
        self.update(key, on=True)

    def act_remove(self, args):
        settings = self.settings()
        places = dict(settings["items"])
        places.pop(args.get("id"), None)
        self.change(custom=[one for one in settings["custom"] if one["id"] != args.get("id")],
                    items=places)

    def act_clear(self, args):
        places = self.settings()["items"]
        self.change(items={name: {**place, "on": False} for name, place in places.items()})
