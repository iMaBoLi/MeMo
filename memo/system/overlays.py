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
import time
from pathlib import Path

from memo.core import atomic
from memo.settings.config import data_folder
from memo.system import winapi
from memo.tools import control

log = logging.getLogger(__name__)

PAGE = Path(__file__).resolve().parent.parent / "ui" / "overlay.html"
TITLE = "MeMo panel"
MAIN_TITLE = "MeMo"
# Logical pixels; Windows scales them by the screen's setting. The panel is a drop
# hanging from the top of the screen: small, wider while something happens, or open.
DROP = (268, 44, 22)  # width, height, roundness of the bottom corners
WIDE = (412, 96, 30)
OPENED = (412, 600, 30)
COUNT = (230, 150, 30)  # the 3, 2, 1 before MeMo gets out of the way
FLARE = 14  # how far the drop curves out where it meets the ceiling
WINDOW = (OPENED[0] + 2 * FLARE, OPENED[1])
SEED = (60, 2, 1)  # where it drips from, and back to
FLOW = 0.36  # seconds one change of shape takes
FRAME = 1 / 90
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
    """Where along the top the panel was left; the middle of the first screen at first."""
    try:
        return {"x": int(json.loads(_place_file().read_text(encoding="utf-8"))["x"])}
    except (OSError, ValueError, KeyError, TypeError):
        first = _monitors()[0]
        return {"x": first["left"] + max(0, (first["width"] - WINDOW[0]) // 2)}


def on_ceiling(x: int, width: int) -> tuple[int, int]:
    """The nearest place where the panel hangs, whole, from the top of a screen."""
    screens = _monitors()
    middle = x + width // 2
    screen = next((s for s in screens if s["left"] <= middle < s["left"] + s["width"]), screens[0])
    x = max(screen["left"], min(x, screen["left"] + screen["width"] - width))
    return x, screen["top"]


def flow(start: tuple, end: tuple, share: float) -> tuple[int, ...]:
    """A shape part of the way to another, running a little past it like a drop."""
    past = share - 1
    eased = 1 + 2.2 * past**3 + 1.2 * past**2
    return tuple(max(1, round(a + (b - a) * eased)) for a, b in zip(start, end, strict=True))


class BoxApi:
    """What the panel may ask of MeMo. Names with _ are not visible to the page."""

    def __init__(self, controller, place: dict[str, int]) -> None:
        self._controller, self._place = controller, place
        self._window = None
        self._hwnd = 0  # the window on Windows, once it is found
        self._open = False
        self._wide = False  # something is happening, or the pointer is over it
        self._counting = False
        self._shape = SEED  # what of the window is visible now
        self._change = 0  # makes an older animation give up
        self._drawing = threading.Lock()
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
        """Slide along the top edge; it never comes off it."""
        scale = winapi.scale(self._hwnd) if self._hwnd else 1
        self._place["x"] += round(dx * scale)
        x, y = on_ceiling(self._place["x"], round(WINDOW[0] * scale))
        self._place["x"] = x
        if self._hwnd:
            inset = (WINDOW[0] - self._shape[0] - 2 * FLARE) / 2
            winapi.move(self._hwnd, x + round(inset * scale), y)
        elif self._window:
            self._window.move(x, y)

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

    def widen(self, on: bool) -> None:
        if bool(on) != self._wide:
            self._wide = bool(on)
            self._fit()

    def _wanted(self) -> tuple[int, int, int]:
        if self._counting:
            return COUNT
        return OPENED if self._open else WIDE if self._wide else DROP

    def _fit(self) -> None:
        """Hang the window from the top of the screen and flow into the wanted shape."""
        shape = self._wanted()
        if self._hwnd:
            self._change += 1
            threading.Thread(target=self._animate, args=(shape, self._change), daemon=True).start()
        elif self._window:  # no window shapes here: the window takes the size itself
            self._window.resize(shape[0] + 2 * FLARE, shape[1])

    def _animate(self, shape: tuple, change: int, seconds: float = FLOW) -> None:
        with self._drawing:
            if change != self._change:
                return
            scale = winapi.scale(self._hwnd)
            start, began = self._shape, time.monotonic()
            while change == self._change:
                share = min(1.0, (time.monotonic() - began) / seconds)
                self._shape = flow(start, shape, share)
                width, height, radius = (round(side * scale) for side in self._shape)
                flare = round(FLARE * scale)
                # The window is never larger than the drop itself (in real pixels), so
                # nothing blank can show under it, even where cutting its shape fails.
                full = round(WINDOW[0] * scale)
                left, top = on_ceiling(self._place["x"], full)
                window = width + 2 * flare
                winapi.place(self._hwnd, left + (full - window) // 2, top, window, height)
                winapi.notch(self._hwnd, window, width, height, radius, flare)
                if share >= 1:
                    return
                time.sleep(FRAME)

    def _retract(self) -> None:
        """Draw the drop back up into the ceiling."""
        if self._hwnd:
            self._change += 1
            self._animate(SEED, self._change, FLOW * 0.6)


class Overlays:
    def __init__(self, controller, webview, main=None) -> None:
        self.controller, self._webview, self._main = controller, webview, main
        self.box: BoxApi | None = None
        self.shown = False
        self._dismissed = False  # closed by hand, until MeMo is in front again
        self._tries = 0
        self._quiet = False  # a task is being recorded or replayed: nothing of MeMo shows
        self._stop = threading.Event()
        self._lock = threading.RLock()

    def start(self) -> None:
        threading.Thread(target=self._run, daemon=True).start()

    def active(self) -> bool:
        """Whether the panel takes over when the window is out of sight."""
        return self.box is not None and not self._dismissed and not self._quiet

    def countdown(self, seconds: int = 3, purpose: str = "record", stop_key: str = "F9") -> None:
        """Count down at the top of the screen, then stay out of sight."""
        with self._lock:
            self._quiet, self._tries = True, 0
            if self._stop.is_set() or (not self.box and not self._create()):
                box = None
            else:
                box = self.box
                self._show(False)
                box._open = box._pinned = False
                box._counting = True
                self._show(True)
        for number in range(seconds, 0, -1):
            if box:
                try:
                    box._window.evaluate_js(f"window.count && window.count({number}, {purpose!r}, {stop_key!r})")
                except Exception:  # only the number is lost
                    log.debug("Could not show the countdown", exc_info=True)
            time.sleep(1)
        with self._lock:
            if box and self.box is box:
                self._show(False)
                box._counting = False
                try:
                    box._window.evaluate_js("window.count && window.count(0)")
                except Exception:
                    log.debug("Could not end the countdown", exc_info=True)
        time.sleep(0.4)  # let the screen repaint without MeMo

    def release(self) -> None:
        """The recording or replay is over: the panel may come back."""
        with self._lock:
            self._quiet = self._dismissed = False

    def _run(self) -> None:
        while not self._stop.wait(EVERY):
            try:
                self.sync()
            except Exception:  # pywebview raises its own types
                log.warning("Could not update the floating panel", exc_info=True)

    def sync(self) -> None:
        with self._lock:
            if self._stop.is_set() or self._quiet:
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
            self.box._retract()
            self.box._window.hide()
            self.shown = False
            return
        windows = sys.platform == "win32"
        front = winapi.foreground() if windows else 0
        if not windows:
            self.box._window.move(*on_ceiling(self.box._place["x"], WINDOW[0]))
        self.box._shape = SEED
        if windows:  # nothing but the seed shows before it starts to flow
            winapi.notch(self.box._hwnd, 1, 1, 1, 1, 0)
        self.box._window.show()
        self.box._fit()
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
            width=WINDOW[0], height=DROP[1], min_size=(40, 40), resizable=False,
            frameless=True, easy_drag=False, on_top=True,
            # Its drop shadow is a window frame of its own, drawn as a white box round the drop.
            shadow=False, background_color="#121627",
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
            winapi.square_corners(api._hwnd)
        api._window.hide()
        if front:
            winapi.focus(front)
        self.box, self.shown = api, False
        log.warning("Floating panel ready")  # warnings are what reaches the log file
        return True

    def toggle(self) -> None:
        """The shortcut: show the panel opened for typing, or fold it away."""
        with self._lock:
            if self._quiet:
                return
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
            self.box._fit()  # also when it was already up, and only had to open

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
