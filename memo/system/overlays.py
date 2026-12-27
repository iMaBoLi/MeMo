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
OFF_SCREEN = -10000  # where the panel is made, so that making it is not seen
TRIES = 3


def _handle(window) -> int:
    """The Windows handle of a pywebview window; 0 when it cannot be read."""
    try:
        return int(window.native.Handle.ToInt64())
    except (AttributeError, TypeError, ValueError):
        return 0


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
    def __init__(self, controller, webview, main=None) -> None:
        self.controller, self._webview, self._main = controller, webview, main
        self.box: BoxApi | None = None
        self.shown = False
        self._dismissed = False  # closed by hand, until MeMo is in front again
        self._tries = 0
        self._stop = threading.Event()
        self._lock = threading.RLock()

    def start(self) -> None:
        threading.Thread(target=self._run, daemon=True).start()

    def active(self) -> bool:
        """Whether the panel takes over when the window is out of sight."""
        return self.box is not None and not self._dismissed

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
            if self.controller._prefs.get("FLOATING_PANEL") != "on":
                if self.box:
                    self._destroy()
                return
            if not self.box and not self._create():
                return
            in_front = self._main_in_front()
            if in_front is None:  # the panel itself has the keyboard: leave it as it is
                return
            if in_front:
                self._dismissed = False
            self._show(self.box._pinned or not (in_front or self._dismissed))

    def _main_in_front(self) -> bool | None:
        """Whether the user is looking at MeMo's window; None while using the panel."""
        if sys.platform == "win32":
            main = _handle(self._main) or winapi.find(MAIN_TITLE)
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
        if on == self.shown or not self.box:
            return
        if not on:
            self.box._window.hide()
            self.shown = False
            return
        windows = sys.platform == "win32"
        front = winapi.foreground() if windows else 0
        if not windows:
            self.box._window.move(*on_screen(self.box._place["x"], self.box._place["y"], *SMALL))
        self.box._fit()
        self.box._window.show()
        if windows:
            winapi.on_top(self.box._hwnd)
        if front:  # appearing must not take the keyboard from the program in use
            winapi.focus(front)
        self.shown = True  # only now: a failure above is tried again
        try:
            self.box._window.evaluate_js("window.enter && window.enter()")  # its entrance
        except Exception:  # only decoration
            log.debug("Could not animate the panel", exc_info=True)

    def _create(self) -> bool:
        """Make the panel's window, out of sight, and hide it until it is wanted."""
        if self._tries >= TRIES:
            return False
        self._tries += 1
        api = BoxApi(self.controller, saved_place())
        # Qt: a second persistent profile on the same folder hangs the new window and leaks
        # memory without end. The main window exists by now, and this one keeps nothing.
        state = getattr(self._webview, "_state", None)
        if state is not None and sys.platform != "win32":
            state["private_mode"] = True
        front = winapi.foreground() if sys.platform == "win32" else 0
        # Made visible, away from the screen: a window that starts hidden may never
        # report that it is ready. Not transparent: WebView2 draws a broken frame then.
        api._window = self._webview.create_window(
            TITLE, str(PAGE), js_api=api, x=OFF_SCREEN, y=OFF_SCREEN,
            width=SMALL[0], height=SMALL[1], min_size=(40, 40), resizable=False,
            frameless=True, easy_drag=False, on_top=True,
            background_color="#121627",
        )
        ready = api._window.events.shown.wait(20)
        if ready and sys.platform == "win32":
            api._hwnd = _handle(api._window) or winapi.find(TITLE)
            ready = bool(api._hwnd)
        if not ready:
            log.warning("The floating panel's window did not open (try %d)", self._tries)
            api._window.destroy()
            return False
        if api._hwnd:
            winapi.tool_window(api._hwnd)  # no button of its own on the taskbar
            winapi.round_corners(api._hwnd)
        api._window.hide()
        if front:
            winapi.focus(front)
        self.box, self.shown = api, False
        log.warning("Floating panel ready")  # warnings are what reaches the log file
        return True

    def toggle(self) -> None:
        """The shortcut: show the panel opened for typing, or fold it away."""
        with self._lock:
            self._tries, self._dismissed = 0, False
            if not self.box:
                self.controller.set_preference("FLOATING_PANEL", "on")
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

    def dismiss(self) -> None:
        """The panel's close button: gone until MeMo's window has been in front again."""
        with self._lock:
            if not self.box:
                return
            self._dismissed = True
            self.box._pinned = self.box._open = False
            self._show(False)

    def _destroy(self) -> None:
        box, self.box, self.shown = self.box, None, False
        self._tries = 0
        if box and box._window:
            box._window.destroy()

    def close(self) -> None:
        self._stop.set()
        with self._lock:
            try:
                self._destroy()
            except Exception:  # the window system may be gone already
                log.debug("Could not close the floating panel", exc_info=True)
