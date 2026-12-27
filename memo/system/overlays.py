"""The floating panel: MeMo's other face while its window is not in front.

It is part of the same program: it has no button of its own on the taskbar, it
appears when the main window is minimized, hidden or behind other programs, and
it goes away when the main window is in front again.
webview is the pywebview module.
"""

import json
import logging
import os
import subprocess
import sys
import threading
from pathlib import Path

from memo.core import atomic
from memo.settings.config import data_folder
from memo.system import winapi
from memo.tools import control

log = logging.getLogger(__name__)

PAGE = Path(__file__).resolve().parent.parent / "ui" / "overlay.html"
TITLE = "MeMo panel"
MAIN_TITLE = "MeMo"
SMALL = (420, 96)  # logical pixels; Windows scales them by the screen's setting
OPENED = (420, 600)
EVERY = 0.3


def _place_file() -> Path:
    return data_folder() / "data" / "status_box.json"


def _monitors() -> list[dict[str, int]]:
    try:
        return control.monitors()
    except Exception:  # mss raises platform-specific errors
        return [{"left": 0, "top": 0, "width": 1280, "height": 720}]


def saved_place() -> dict[str, int]:
    """Where the panel was left; the middle of the top of the first screen at first."""
    try:
        found = json.loads(_place_file().read_text(encoding="utf-8"))
        return {"x": int(found["x"]), "y": int(found["y"])}
    except (OSError, ValueError, KeyError, TypeError):
        pass
    return {"x": max(0, (_monitors()[0]["width"] - SMALL[0]) // 2), "y": 8}


def on_screen(x: int, y: int, width: int, height: int) -> tuple[int, int]:
    """The nearest place where the whole panel is on a screen."""
    screens = _monitors()
    middle = x + width // 2
    screen = next(
        (s for s in screens if s["left"] <= middle < s["left"] + s["width"]
         and s["top"] <= y < s["top"] + s["height"]),
        screens[0],
    )
    x = max(screen["left"], min(x, screen["left"] + screen["width"] - width))
    y = max(screen["top"], min(y, screen["top"] + screen["height"] - height))
    return x, y


class BoxApi:
    """What the panel may ask of MeMo. Names with _ are not visible to the page."""

    def __init__(self, controller, place: dict[str, int]) -> None:
        self._controller, self._place = controller, place
        self._window = None
        self._hwnd = 0  # the window on Windows, once it is found
        self._open = False
        self._pinned = False  # asked for with the shortcut: shown even with MeMo in front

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
        scale = winapi.scale(self._hwnd) if self._hwnd else 1
        self._place["x"] += round(dx * scale)
        self._place["y"] += round(dy * scale)
        if self._hwnd:
            winapi.move(self._hwnd, self._place["x"], self._place["y"])
        elif self._window:
            self._window.move(self._place["x"], self._place["y"])

    def dropped(self) -> None:
        """Keep the new position."""
        path = _place_file()
        path.parent.mkdir(parents=True, exist_ok=True)
        atomic.write_text(path, json.dumps(self._place))

    def expand(self, on: bool) -> None:
        self._open = bool(on)
        if not self._open:
            self._pinned = False
        self._fit()

    def _fit(self) -> None:
        """Give the window the size of its page, and keep all of it on the screen."""
        width, height = OPENED if self._open else SMALL
        if self._hwnd:
            # Set in real pixels, so that no part is cut off at 125% or 150% scaling.
            scale = winapi.scale(self._hwnd)
            width, height = round(width * scale), round(height * scale)
            x, y = on_screen(self._place["x"], self._place["y"], width, height)
            winapi.place(self._hwnd, x, y, width, height)
        elif self._window:
            self._window.resize(width, height)


class Overlays:
    def __init__(self, controller, webview) -> None:
        self.controller, self._webview = controller, webview
        self.box: BoxApi | None = None
        self.shown = False
        self._stop = threading.Event()
        self._lock = threading.RLock()

    def start(self) -> None:
        threading.Thread(target=self._run, daemon=True).start()

    def active(self) -> bool:
        """Whether the panel takes over when the window is out of sight."""
        return self.box is not None

    def _run(self) -> None:
        while not self._stop.wait(EVERY):
            try:
                self.sync()
            except Exception:  # pywebview raises its own types
                log.warning("Could not update the floating panel", exc_info=True)

    def sync(self) -> None:
        with self._lock:
            if self._stop.is_set():
                return
            if self.controller._prefs.get("STATUS_BAR") != "on":
                if self.box:
                    self._destroy()
                return
            if not self.box:
                self._create()
            self._find()
            in_front = self._main_in_front()
            if in_front is None:  # the panel itself has the keyboard: leave it as it is
                return
            self._show(self.box._pinned or not in_front)

    def _find(self) -> None:
        if sys.platform != "win32":
            return
        hwnd = winapi.find(TITLE)
        if hwnd and hwnd != self.box._hwnd:
            self.box._hwnd = hwnd
            winapi.tool_window(hwnd)  # no button of its own on the taskbar
            self.box._fit()
            winapi.round_corners(hwnd)

    def _main_in_front(self) -> bool | None:
        """Whether the user is looking at MeMo's window; None while using the panel."""
        if sys.platform == "win32":
            main = winapi.find(MAIN_TITLE)
            if not main or not winapi.visible(main):
                return False
            front = winapi.foreground()
            if front and front == self.box._hwnd:
                return None
            return winapi.owned(front)  # the window or one of its dialogs
        if not self.controller.visible:
            return False
        try:
            def ask(*args: str) -> str:
                return subprocess.run(
                    ["xdotool", *args], capture_output=True, text=True, check=True, timeout=2
                ).stdout.strip()

            window = ask("getactivewindow")
            if ask("getwindowname", window) == TITLE:
                return None
            return int(ask("getwindowpid", window)) == os.getpid()
        except (OSError, ValueError, subprocess.SubprocessError):
            return True  # not knowable here: only a minimized window brings the panel

    def _show(self, on: bool) -> None:
        if on == self.shown or not self.box or (sys.platform == "win32" and not self.box._hwnd):
            return
        self.shown = on
        if not on:
            self.box._window.hide()
            return
        front = winapi.foreground() if sys.platform == "win32" else 0
        self.box._window.show()
        self.box._fit()
        if front:  # appearing must not take the keyboard from the program in use
            winapi.focus(front)

    def _create(self) -> None:
        api = BoxApi(self.controller, saved_place())
        # Qt: a second persistent profile on the same folder hangs the new window and leaks
        # memory without end. The main window exists by now, and this one keeps nothing.
        state = getattr(self._webview, "_state", None)
        if state is not None and sys.platform != "win32":
            state["private_mode"] = True
        # Not transparent: WebView2 draws a broken frame around a transparent window.
        api._window = self._webview.create_window(
            TITLE, str(PAGE), js_api=api, x=api._place["x"], y=api._place["y"],
            width=SMALL[0], height=SMALL[1], min_size=(40, 40), resizable=False,
            frameless=True, easy_drag=False, on_top=True, hidden=True,
            background_color="#121627",
        )
        self.box, self.shown = api, False

    def toggle(self) -> None:
        """The shortcut: show the panel opened for typing, or fold it away."""
        with self._lock:
            if not self.box:
                self.controller.set_preference("STATUS_BAR", "on")
                self.sync()
            if not self.box:
                return
            if self.shown and self.box._open:
                self.box.expand(False)
                return
            self.box._pinned = True
            self.box._open = True
            self._show(True)
            self.box._fit()

    def _destroy(self) -> None:
        box, self.box, self.shown = self.box, None, False
        if box and box._window:
            box._window.destroy()

    def close(self) -> None:
        self._stop.set()
        with self._lock:
            try:
                self._destroy()
            except Exception:  # the window system may be gone already
                log.debug("Could not close the floating panel", exc_info=True)
