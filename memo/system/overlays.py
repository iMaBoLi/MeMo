"""The status box: a small window that stays above every program.

Closed, it shows what MeMo is doing and how far along; opened, it also has the
steps, the answer, quick actions, recent commands and a text field.
webview is the pywebview module.
"""

import json
import logging
import sys
import threading
from pathlib import Path

from memo.core import atomic
from memo.settings.config import data_folder
from memo.tools import control

log = logging.getLogger(__name__)

PAGE = Path(__file__).resolve().parent.parent / "ui" / "overlay.html"
SMALL = (440, 104)
OPENED = (440, 620)
EVERY = 0.4


def _place_file() -> Path:
    return data_folder() / "data" / "status_box.json"


def saved_place() -> dict[str, int]:
    """Where the box was left; the middle of the top of the first screen at first."""
    try:
        found = json.loads(_place_file().read_text(encoding="utf-8"))
        return {"x": int(found["x"]), "y": int(found["y"])}
    except (OSError, ValueError, KeyError, TypeError):
        pass
    try:
        width = control.monitors()[0]["width"]
    except Exception:  # mss raises platform-specific errors
        width = 1280
    return {"x": max(0, (width - SMALL[0]) // 2), "y": 8}


class BoxApi:
    """What the window may ask of MeMo. Names with _ are not visible to the page."""

    def __init__(self, controller, place: dict[str, int]) -> None:
        self._controller, self._place = controller, place
        self._window = None
        self._open = False

    def view(self) -> dict:
        view = {**self._controller.status.view(), "open": self._open}
        if self._open:
            try:
                view["recent"] = self._controller.command_history()[:8]
            except (OSError, ValueError):
                view["recent"] = []
        return view

    def act(self, action: str, value: str = "") -> str:
        try:
            return self._controller.status.act(str(action), str(value))
        except (OSError, ValueError, KeyError) as error:
            return str(error)

    def move(self, dx: float, dy: float) -> None:
        self._place["x"] += int(dx)
        self._place["y"] += int(dy)
        if self._window:
            self._window.move(self._place["x"], self._place["y"])

    def dropped(self) -> None:
        """Keep the new position."""
        path = _place_file()
        path.parent.mkdir(parents=True, exist_ok=True)
        atomic.write_text(path, json.dumps(self._place))

    def expand(self, on: bool) -> None:
        self._open = bool(on)
        if self._window:
            self._window.resize(*(OPENED if self._open else SMALL))


class Overlays:
    def __init__(self, controller, webview) -> None:
        self.controller, self._webview = controller, webview
        self.box: BoxApi | None = None
        self._stop = threading.Event()
        self._lock = threading.Lock()

    def start(self) -> None:
        threading.Thread(target=self._run, daemon=True).start()

    def active(self) -> bool:
        """Whether something of MeMo is on the desktop."""
        return self.box is not None

    def _run(self) -> None:
        while not self._stop.wait(EVERY):
            try:
                self.sync()
            except Exception:  # pywebview raises its own types
                log.warning("Could not update the status box", exc_info=True)

    def sync(self) -> None:
        with self._lock:
            if self._stop.is_set():
                return
            wanted = self.controller._prefs.get("STATUS_BAR") == "on"
            if wanted and not self.box:
                self._create()
            elif not wanted and self.box:
                self._destroy()

    def _create(self) -> None:
        api = BoxApi(self.controller, saved_place())
        # Qt: a second persistent profile on the same folder hangs the new window and leaks
        # memory without end. The main window exists by now, and this one keeps nothing.
        state = getattr(self._webview, "_state", None)
        if state is not None and sys.platform != "win32":
            state["private_mode"] = True
        api._window = self._webview.create_window(
            "MeMo status", str(PAGE), js_api=api, x=api._place["x"], y=api._place["y"],
            width=SMALL[0], height=SMALL[1], min_size=(40, 40), resizable=False,
            frameless=True, easy_drag=False, on_top=True, transparent=True,
            background_color="#0b0d12",
        )
        self.box = api

    def toggle(self) -> None:
        """The mini mode shortcut: open the box for typing, or fold it away."""
        if not self.box:
            self.controller.set_preference("STATUS_BAR", "on")
            self.sync()
        if self.box:
            self.box.expand(not self.box._open)

    def _destroy(self) -> None:
        box, self.box = self.box, None
        if box and box._window:
            box._window.destroy()

    def close(self) -> None:
        self._stop.set()
        with self._lock:
            try:
                self._destroy()
            except Exception:  # the window system may be gone already
                log.debug("Could not close the status box", exc_info=True)
