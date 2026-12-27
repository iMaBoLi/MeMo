"""A phone beside the computer: send commands and text, and watch the work."""

import logging
import secrets
import threading
import uuid
from collections import deque
from datetime import datetime

from memo.core import companion_server
from memo.core.audit import redact
from memo.features.base import (
    Feature,
    FeatureError,
    button,
    buttons,
    heading,
    item,
    items,
    note,
    text,
)
from memo.system import clipboard

log = logging.getLogger(__name__)

KEPT = 20
DEVICES = 10
MAX_TEXT = 8000


class Companion(Feature):
    id = "companion"
    title = "Phone companion"
    summary = "Send commands and text from your phone, and watch the work"
    group = "Agent"
    live = True

    def __init__(self, hub) -> None:
        super().__init__(hub)
        self.server: companion_server.CompanionServer | None = None
        self.pairing = companion_server.Pairing()
        self.done: deque[dict] = deque(maxlen=KEPT)
        self.received: deque[str] = deque(maxlen=KEPT)
        self.failed = ""  # why the server could not start
        self._command = ""
        self._failed_step = False
        self._number = 0
        self._lock = threading.RLock()

    def _data(self):
        return self.store({"on": False, "devices": []})

    # The server.

    def _start(self) -> None:
        with self._lock:
            if self.server:
                return
            try:
                self.server = companion_server.CompanionServer(
                    self.hub.data_dir / "config", self)
                self.failed = ""
            except (OSError, ValueError) as error:
                self.failed = str(error)
                log.warning("Could not start the companion", exc_info=True)

    def _stop(self) -> None:
        with self._lock:
            if self.server:
                self.server.close()
                self.server = None
            self.done.clear()
            self.received.clear()

    def tick(self) -> None:
        if not self.server and not self.failed and self._data().load()["on"]:
            self._start()

    def close(self) -> None:
        self._stop()

    def observe(self, kind: str, data: dict) -> None:
        if not self.server:
            return
        if kind == "mission":
            self._command, self._failed_step = redact(str(data.get("text", ""))), False
        elif kind == "step":
            self._failed_step |= not data.get("ok", True)
        elif kind in ("reply", "error", "stopped") and self._command:
            self._number += 1
            self.done.appendleft({
                "number": self._number,
                "command": self._command,
                "reply": redact(str(data.get("text", "")))[:600],
                "ok": kind == "reply" and not self._failed_step,
            })
            self._command = ""

    # What the server asks.

    def pair(self, code: str, name: str) -> str:
        with self._lock:
            store = self._data()
            data = store.load()
            if len(data["devices"]) >= DEVICES or not self.pairing.take(code.strip()):
                return ""
            token = secrets.token_urlsafe(32)
            data["devices"].append({
                "id": uuid.uuid4().hex,
                "name": name.strip()[:40] or "Phone",
                "token": companion_server.digest(token),
                "since": datetime.now().isoformat(timespec="minutes"),
            })
            store.save(data)
        self.hub.emit("reminder", text="A phone was paired with MeMo.")
        return token

    def device(self, token: str) -> str:
        """The id of the paired phone this token belongs to; "" for anyone else."""
        wanted = companion_server.digest(token)
        for one in self._data().load()["devices"]:
            if secrets.compare_digest(one["token"], wanted):
                return one["id"]
        return ""

    def request(self, device: str, method: str, path: str, data: dict) -> tuple[int, dict]:
        if method == "GET" and path == "/status":
            return 200, self.status()
        if method != "POST":
            return 404, {"error": "There is nothing here."}
        if path == "/disconnect":
            self._forget(device)
            return 200, {}
        content = str(data.get("text", "")).strip()[:MAX_TEXT]
        if path not in ("/command", "/send"):
            return 404, {"error": "There is nothing here."}
        if not content:
            return 400, {"error": "Write something first."}
        if path == "/command":
            if not self.hub.controller._api_command(content):
                return 409, {"error": "MeMo is not ready yet."}
            return 202, {}
        try:
            clipboard.write(content)
        except clipboard.ClipboardError as error:
            return 409, {"error": str(error)}
        self.received.appendleft(content)
        self.hub.emit("reminder", text="Your phone sent text; it is on the clipboard.")
        return 200, {}

    def status(self) -> dict:
        running = []
        mission = self.hub.features["mission"]
        if current := mission.current:
            state = "⏳ منتظر تأیید روی کامپیوتر" if mission.waiting_for else "⏳"
            running.append(f"{state} {current['command']} ({len(current['steps'])})")
        assistant = self.hub.controller._assistant
        running += assistant.queued() if assistant else []
        tasks = [one["title"] for one in self.hub.controller.tasks() if not one.get("done")]
        return {"running": running, "done": list(self.done), "tasks": tasks[:30]}

    # The page.

    def _forget(self, device: str) -> None:
        with self._lock:
            store = self._data()
            data = store.load()
            data["devices"] = [one for one in data["devices"] if one["id"] != device]
            store.save(data)

    def page(self):
        data = self._data().load()
        blocks = [
            note("Your phone opens a page that MeMo serves on your own network. Nothing goes "
                 "through the internet, and risky actions are still approved on this computer."),
            buttons(
                button("Turn off", "toggle", on=False) if data["on"]
                else button("Turn on", "toggle", on=True)
            ),
        ]
        if self.failed:
            blocks.append(text(self.failed))
        if data["on"] and self.server:
            blocks += [
                note("Open this address on the phone, on the same network. The browser warns "
                     "about the certificate once: accept it only if the fingerprint matches."),
                text(f"{self.server.url}\n\nSHA-256: {self.server.fingerprint}"),
                buttons(button("New pairing code", "code")),
            ]
            if code := self.pairing.current():
                blocks.append(text(code))
        blocks += [
            heading("Paired phones"),
            items(
                [item(one["name"], one["since"].replace("T", " "),
                      button("Disconnect", "revoke", "Disconnect this phone?", id=one["id"]))
                 for one in data["devices"]],
                "No phone is paired.",
            ),
            heading("Received from the phone"),
            items(
                [item(one[:80], "", button("Copy", "copy", text=one)) for one in self.received],
                "Nothing has arrived yet.",
            ),
        ]
        return blocks

    def act_toggle(self, args):
        on = args.get("on") is True
        store = self._data()
        data = store.load()
        data["on"] = on
        store.save(data)
        self.failed = ""
        if not on:
            self._stop()
            return "The phone companion is off."
        self._start()
        if self.failed:
            raise FeatureError("The phone companion could not start.")
        return "The phone companion is on."

    def act_code(self, _):
        if not self.server:
            raise FeatureError("Turn the phone companion on first.")
        self.pairing.new()
        return "The code works once, for five minutes."

    def act_revoke(self, args):
        self._forget(str(args.get("id", "")))
        return "Disconnected."

    def act_copy(self, args):
        clipboard.write(str(args.get("text", "")))
        return "Copied."
