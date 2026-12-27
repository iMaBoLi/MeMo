"""A small toolbar beside text the user has just selected.

On Linux it appears by itself (the system knows the selection). Elsewhere, and in
programs that do not report it, a keyboard shortcut copies the selection first.
Nothing is sent anywhere until a button is pressed.
"""

import sys
import time

from memo.features import clipboard
from memo.features.base import Feature, FeatureError, field, form, note
from memo.features.textactions import ACTIONS, LANGUAGES, MAX_TEXT
from memo.system import pointer
from memo.tools.base import ToolError

OTHER = {"note": "Save as a note", "task": "Add as a task", "ask": "Send to MeMo"}
SIZE = (430, 112)
RESULT = (430, 300)
STAYS = 12.0  # seconds, when nothing is pressed


class Selection(Feature):
    id = "selection"
    title = "Selection toolbar"
    summary = "Quick actions beside the text you select"

    def __init__(self, hub) -> None:
        super().__init__(hub)
        self.text = ""
        self.result = ""
        self._seen: str | None = None  # the selection at the last look
        self._until = 0.0
        self._serial = 0
        self._at = (0, 0)
        self._drawn = 0

    def settings(self) -> dict:
        saved = self.store({}, "selection").load()
        return {"on": False, "language": "Persian",
                "actions": [*ACTIONS, *OTHER], **saved}

    def every_action(self) -> dict[str, str]:
        custom = self.hub.features["text"].custom().load()
        return {**{key: label for key, (label, _) in ACTIONS.items()},
                **{one["id"]: one["name"] for one in custom}, **OTHER}

    def show(self, text: str) -> None:
        self.text, self.result = text.strip()[:MAX_TEXT], ""
        self._serial += 1
        x, y = pointer.position()
        self._at = (max(0, x - 40), y + 18)
        self._until = time.monotonic() + STAYS

    def look(self) -> None:
        """Show the toolbar when the selection has changed (Linux only)."""
        if sys.platform != "linux" or not self.settings()["on"]:
            self._seen = None
            return
        try:
            found = clipboard.read(selection=True).strip()
        except ToolError:
            self._seen = ""  # nothing is selected
            return
        # What was already selected when this was switched on is not news.
        if self._seen is not None and found != self._seen and len(found) >= 3:
            self.show(found)
        self._seen = found

    def tick(self) -> None:
        self.look()

    def capture(self) -> None:
        """The shortcut: take the selection of the program in front."""
        try:
            text = ""
            if sys.platform == "linux":
                text = clipboard.read(selection=True).strip()
            if not text:
                before = clipboard.read()
                clipboard.write("")
                pointer.press_copy()
                text = clipboard.read().strip()
                clipboard.write(before)
        except Exception as error:  # pynput raises platform-specific errors
            self.hub.emit("error", text=f"Could not read the selection: {error}")
            return
        if text:
            self.show(text)

    def hotkeys(self) -> dict:
        keys = self.hub.features["appearance"].data().load()["keys"].get("selection", "")
        return {keys: self.capture} if keys else {}

    def windows(self) -> dict:
        if not self.text or (not self.result and time.monotonic() > self._until):
            return {}
        width, height = RESULT if self.result else SIZE
        return {"selection": {"x": self._at[0], "y": self._at[1], "width": width,
                              "height": height, "serial": self._serial}}

    def window_view(self, name: str) -> dict:
        labels = self.every_action()
        if self._drawn != self._serial and not self.result:
            # Its time starts when it can be seen: a slow computer takes a while to draw it.
            self._drawn = self._serial
            self._until = time.monotonic() + STAYS
        return {
            "name": name, "state": "idle", "opacity": 100, "motion": True,
            "prefs": self.hub.controller._prefs, "text": self.text[:80],
            "look": self.hub.features["appearance"].look(),
            "result": self.result,
            "actions": [[key, labels[key]] for key in self.settings()["actions"]
                        if key in labels],
        }

    def window_act(self, name: str, action: str, value: str = "") -> str:
        if action == "hide":
            self.text = self.result = ""
        elif action == "copy" and self.result:
            clipboard.write(self.result)
            return "Copied."
        elif action == "run" and self.text:
            return self.perform(value)
        return ""

    def perform(self, key: str) -> str:
        if key not in self.every_action():
            raise FeatureError("That action no longer exists.")
        actions = self.hub.features["text"]
        self._until = time.monotonic() + 600  # the model may take a while
        if key in OTHER:
            done = actions.act_run({"text": self.text, "action": key,
                                    "language": self.settings()["language"]})
            self.text = ""
            return done
        self.result = actions.apply(key, self.text, self.settings()["language"])
        return ""

    def page(self):
        settings = self.settings()
        written = "Set a shortcut for the selection toolbar in Themes and accessibility."
        return [
            note("Select text in any program and the toolbar appears beside it (Linux). "
                 "Elsewhere use the keyboard shortcut."),
            note(written),
            form("save", "Save",
                 field("on", "Show the toolbar when I select text", "check", settings["on"]),
                 field("language", "Language", "select", settings["language"], LANGUAGES),
                 *[field(f"use-{key}", label, "check", key in settings["actions"])
                   for key, label in self.every_action().items()]),
        ]

    def act_save(self, args):
        language = args.get("language")
        self.store({}, "selection").save({
            "on": args.get("on") is True,
            "language": language if language in LANGUAGES else "Persian",
            "actions": [key for key in self.every_action() if args.get(f"use-{key}") is True],
        })
        return "Saved."
