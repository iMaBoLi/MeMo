"""The small windows that live on the desktop, outside MeMo's own window.

Features say which windows they want (Feature.windows), what each shows
(window_view) and what a click does (window_act). This keeps the real windows
matching that. webview is the pywebview module, or a stand-in in tests.
"""

import logging
import sys
import threading
from pathlib import Path

from memo.tools.base import ToolError

log = logging.getLogger(__name__)

PAGE = Path(__file__).resolve().parent.parent / "ui" / "overlay.html"
EXPANDED = (340, 440)  # an opened window is at least this large
EVERY = 0.4


class OverlayApi:
    """What one window may ask of MeMo. Names with _ are not visible to the page."""

    def __init__(self, manager: "Overlays", name: str, feature, place: dict) -> None:
        self._manager, self._name, self._feature = manager, name, feature
        self._window = None
        self._place = dict(place)
        self._open = False

    def view(self) -> dict:
        try:
            found = self._feature.window_view(self._name)
        except Exception:  # a broken source must not break the window
            log.warning("Could not draw %s", self._name, exc_info=True)
            return {}
        return {**found, "open": self._open}

    def language(self, code: str) -> dict:
        return self._manager.controller.ui_language(str(code))

    def act(self, action: str, value: str = "") -> str:
        try:
            return self._feature.window_act(self._name, str(action), str(value)) or ""
        except (ToolError, OSError, ValueError, KeyError) as error:
            return str(error)

    def move(self, dx: float, dy: float) -> None:
        self._place["x"] += int(dx)
        self._place["y"] += int(dy)
        if self._window:
            self._window.move(self._place["x"], self._place["y"])

    def dropped(self) -> None:
        """Keep the new position."""
        self._manager.moved(self._name, self._feature, self._place)

    def expand(self, on: bool) -> None:
        self._open = bool(on)
        if not self._window:
            return
        width, height = self._place["width"], self._place["height"]
        if self._open:
            width, height = max(width, EXPANDED[0]), max(height, EXPANDED[1])
        self._window.resize(width, height)


class Overlays:
    def __init__(self, controller, webview) -> None:
        self.controller, self._webview = controller, webview
        self.open: dict[str, OverlayApi] = {}
        self._stop = threading.Event()
        self._lock = threading.Lock()
        self._thread: threading.Thread | None = None

    def start(self) -> None:
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()

    def active(self) -> bool:
        """Whether something of MeMo is on the desktop."""
        return bool(self.open)

    def _run(self) -> None:
        while not self._stop.wait(EVERY):
            try:
                self.sync()
            except Exception:  # pywebview raises its own types
                log.warning("Could not update the desktop windows", exc_info=True)

    def wanted(self) -> dict:
        found = {}
        for feature in self.controller._hub.features.values():
            try:
                for name, place in feature.windows().items():
                    found[name] = (feature, place)
            except Exception:
                log.warning("%s failed", feature.id, exc_info=True)
        return found

    def sync(self) -> None:
        with self._lock:
            if self._stop.is_set():
                return
            wanted = self.wanted()
            for name in list(self.open):
                api = self.open[name]
                if name not in wanted or wanted[name][1].get("serial") != api._place.get("serial"):
                    self._destroy(name)
            for name, (feature, place) in wanted.items():
                if name not in self.open:
                    self._create(name, feature, place)
                else:
                    self._follow(self.open[name], place)

    def _create(self, name: str, feature, place: dict) -> None:
        api = OverlayApi(self, name, feature, place)
        # Qt: a second persistent profile on the same folder hangs the new window and leaks
        # memory without end. The main window exists by now, and these keep nothing.
        state = getattr(self._webview, "_state", None)
        if state is not None and sys.platform != "win32":
            state["private_mode"] = True
        options = dict(
            js_api=api, x=place["x"], y=place["y"], width=place["width"],
            height=place["height"], min_size=(40, 40), resizable=False, frameless=True,
            easy_drag=False, on_top=True, transparent=not place.get("solid"),
            background_color="#0b0d12",
        )
        api._window = self._webview.create_window(f"MeMo {name}", f"{PAGE}#{name}", **options)
        self.open[name] = api

    def _follow(self, api: OverlayApi, place: dict) -> None:
        """Apply a size changed on the settings page."""
        size = (place["width"], place["height"])
        if size != (api._place["width"], api._place["height"]):
            api._place["width"], api._place["height"] = size
            api.expand(api._open)

    def _destroy(self, name: str) -> None:
        api = self.open.pop(name)
        if api._window:
            api._window.destroy()

    def moved(self, name: str, feature, place: dict) -> None:
        if hasattr(feature, "update"):
            feature.update(name, x=place["x"], y=place["y"])

    def close(self) -> None:
        self._stop.set()
        with self._lock:
            for name in list(self.open):
                try:
                    self._destroy(name)
                except Exception:  # the window system may be gone already
                    log.debug("Could not close %s", name, exc_info=True)
