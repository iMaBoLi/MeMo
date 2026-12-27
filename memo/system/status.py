"""What MeMo is doing, as the status box on the desktop shows it.

memo/system/overlays.py turns this into a window.
"""

import time

FLASH_SECONDS = 4.0
REPLY_SECONDS = 30.0
REPLY_TEXT = 600


class Status:
    def __init__(self, controller) -> None:
        self.controller = controller
        self._state, self._until = "idle", 0.0
        self.task = ""  # the command being worked on
        self.step = ""  # the tool in use
        self.reply, self._reply_until = "", 0.0
        self.confirm: dict = {}
        self.steps: list[str] = []  # the tools used for the current command

    def state(self) -> str:
        if self._state in ("success", "error", "listening") and time.monotonic() > self._until:
            self._state = "idle"
        return self._state

    def _flash(self, state: str) -> None:
        self._state, self._until = state, time.monotonic() + FLASH_SECONDS

    def say(self, text: str) -> None:
        text = str(text).strip()
        self.reply = text if len(text) <= REPLY_TEXT else text[: REPLY_TEXT - 1] + "…"
        self._reply_until = time.monotonic() + REPLY_SECONDS

    def observe(self, kind: str, data: dict) -> None:
        if kind in ("wake", "partial", "listening"):
            self._flash("listening")
        elif kind == "transcribing":
            self._state, self.step = "thinking", "transcribing"
        elif kind == "transcript":
            self.task = str(data.get("text", ""))[:200]
            self.reply, self.steps = "", []
        elif kind == "busy":
            self._state, self.step = "thinking", ""
        elif kind == "action":
            self._state, self.step = "working", str(data.get("tool", "")).replace("_", " ")
            self.steps = [*self.steps, self.step][-20:]
        elif kind == "confirm":
            self._state = "waiting"
            self.confirm = {
                "id": data.get("id"),
                "tool": str(data.get("tool", "")).replace("_", " "),
                "risk": data.get("risk"),
            }
        elif kind == "confirm_closed":
            self.confirm = {}
            if self._state == "waiting":
                self._state = "working"
        elif kind in ("reply", "done", "error"):
            self._flash("error" if kind == "error" else "success")
            self.say(data.get("text", ""))
            self.step = ""
        elif kind == "expired":
            self.say("The question timed out, so nothing was done. Ask again.")
        elif kind == "reminder":
            self.say(data.get("text", ""))
        elif kind in ("idle", "stopped"):
            self._state, self.step, self.confirm = "idle", "", {}

    def view(self) -> dict:
        controller = self.controller
        microphone = controller._microphone
        return {
            "phase": controller._phase,
            "state": self.state(),
            "task": self.task,
            "step": self.step,
            "reply": self.reply if time.monotonic() < self._reply_until else "",
            "confirm": self.confirm,
            "steps": self.steps[-5:],
            "steps_total": len(self.steps),
            "startup": controller.startup.view(),
            "error": controller._error,
            "fetch": dict(controller._fetch) if controller._fetch else None,
            "importing": controller._import,
            "voice": controller._voice,
            "resumable": bool(controller._assistant and controller._assistant.resumable),
            "microphone": controller.listening and microphone is not None,
            "level": microphone.level if microphone else 0.0,
            "prefs": controller._prefs,
        }

    def act(self, action: str, value: str = "") -> str:
        """What a click in the status box does. Returns what to show, if anything."""
        controller = self.controller
        value = str(value).strip()[:2000]
        if action == "command" and value:
            if controller._phase != "ready":
                return "MeMo is not ready yet. Wait until the model is loaded."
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
        elif action == "record":
            return controller.start_demo()
        elif action == "open":
            controller.on_attention()
        elif action == "new":
            if not controller.new_chat():
                return "Wait until the current task is finished, or press Stop."
            self.task, self.reply, self.steps = "", "", []
        elif action == "resume":
            controller.resume()
        elif action == "start" and controller._phase in ("setup", "error"):
            controller.install()
        elif action == "speak":
            on = controller._prefs.get("SPEAK") == "on"
            controller.set_preference("SPEAK", "off" if on else "on")
        elif action == "always":
            on = controller._prefs.get("WAKE_WORD") == "on"
            controller.set_preference("WAKE_WORD", "off" if on else "on")
        elif action == "theme" and value in ("dark", "light"):
            controller.set_preference("THEME", value)
        elif action == "copy" and value:
            controller.clipboard_write(value)
            return "Copied."
        elif action == "hide":
            controller.dismiss_panel()
        return ""
