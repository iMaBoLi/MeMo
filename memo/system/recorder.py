"""Record what the user does with the mouse and keyboard, to do the same again.

The screen is watched like a video while recording, so every step has the picture
the user was looking at when doing it. Only the monitor chosen in Settings is
recorded. The stop key (F9 unless changed in Settings) ends the recording.
"""

import base64
import io
import logging
import sys
import threading
import time
from collections.abc import Callable
from typing import Any

from memo.system import winapi
from memo.tools import control, lookalike
from memo.tools.desktop import NAMED_KEYS

log = logging.getLogger(__name__)

STOP_KEY = "f9"
MAX_STEPS = 300
EVERY = 0.25  # seconds between two looks at the screen
SIDE = 960  # pictures kept for the model
DRAG = 12  # pixels the pointer moves before a click counts as a drag
DOUBLE = 0.4  # seconds between the two halves of a double click
LONG = 0.3  # a button held longer than this is held as long again when replayed
PICTURES = 4  # how many the model is shown: its memory is small
# pynput names a key by its side; the tools do not care which one it was.
_MODIFIERS = {
    "ctrl": "ctrl", "ctrl_l": "ctrl", "ctrl_r": "ctrl", "alt": "alt", "alt_l": "alt",
    "alt_r": "alt", "alt_gr": "alt", "shift": "shift", "shift_l": "shift", "shift_r": "shift",
    "cmd": "cmd", "cmd_l": "cmd", "cmd_r": "cmd",
}


class Recorder:
    def __init__(self, finished: Callable[[], None], stop_key: str = STOP_KEY) -> None:
        self._stop_key = stop_key
        self._finished = finished  # called when the user presses the stop key
        self._lock = threading.Lock()
        self._over = threading.Event()
        self._listeners: list[Any] = []
        self.steps: list[dict[str, Any]] = []
        self.pictures: list[Any] = []  # one for each step
        self._frame = None
        self._area: dict[str, int] = {}
        self._held: set[str] = set()
        self._alone = ""  # a modifier pressed with nothing else so far
        self._down: tuple | None = None  # the mouse button being held
        self._began = 0.0
        self._ended = 0.0  # when the last step happened
        self._clicked = 0.0

    def start(self) -> None:
        from pynput import keyboard, mouse

        control.reset_monitor()
        self._area = control.current_monitor()
        self._frame = self._look()
        self._began = time.monotonic()
        threading.Thread(target=self._watch, daemon=True).start()
        self._listeners = [
            mouse.Listener(on_click=self._on_click, on_scroll=self._on_scroll),
            keyboard.Listener(on_press=self._on_press, on_release=self._on_release),
        ]
        for listener in self._listeners:
            listener.start()

    def stop(self) -> None:
        self._over.set()
        for listener in self._listeners:
            listener.stop()
        self._listeners = []

    def _look(self):
        from PIL import Image

        image = control.grab()
        if max(image.size) > SIDE:
            ratio = SIDE / max(image.size)
            size = (round(image.width * ratio), round(image.height * ratio))
            image = image.resize(size, Image.Resampling.BILINEAR, reducing_gap=2)
        return image

    def _watch(self) -> None:
        while not self._over.wait(EVERY):
            try:
                self._frame = self._look()
            except Exception:  # capture raises platform-specific errors
                log.debug("Could not record a picture", exc_info=True)

    def _grid(self, x: int, y: int) -> tuple[int, int] | None:
        """The point on the 0 to 1000 grid; None when it is on another monitor."""
        area = self._area
        across = (x - area["left"]) / max(1, area["width"] - 1)
        down = (y - area["top"]) / max(1, area["height"] - 1)
        if not (0 <= across <= 1 and 0 <= down <= 1):
            return None
        return round(across * control.GRID), round(down * control.GRID)

    def _add(self, tool: str, args: dict[str, Any], picture=None, at: float = 0) -> None:
        """Call with the lock held. at: when it began, if not now."""
        if len(self.steps) >= MAX_STEPS:
            return
        now = time.monotonic()
        # pause: from the end of the previous action to the start of this one.
        pause = (at or now) - (self._ended or self._began)
        self.steps.append({"tool": tool, "args": args, "pause": round(max(0.0, pause), 3),
                           "at": round((at or now) - self._began, 3)})
        self.pictures.append(picture or self._frame)
        self._ended = now

    def _on_click(self, x, y, button, pressed) -> None:
        name = getattr(button, "name", "")
        if name not in ("left", "right", "middle") or _own(x, y):
            return
        with self._lock:
            if pressed:
                at = time.monotonic()
                self._down = (name, int(x), int(y), self._frame, at, self._surroundings(x, y))
                return
            down, self._down = self._down, None
            if not down or down[0] != name:
                return
            _, from_x, from_y, picture, pressed_at, look = down
            start, end = self._grid(from_x, from_y), self._grid(int(x), int(y))
            if not start or not end:
                return
            if name == "left" and max(abs(x - from_x), abs(y - from_y)) > DRAG:
                self._add("drag", {"x": start[0], "y": start[1], "to_x": end[0],
                                   "to_y": end[1], "target": "recorded drag"}, picture, pressed_at)
                self._hold(time.monotonic() - pressed_at)
                self._remember(look)
                return
            last = self.steps[-1] if self.steps else None
            if (last and last["tool"] == "click" and time.monotonic() - self._clicked < DOUBLE
                    and last["args"].get("button", "left") == name
                    and abs(last["args"]["x"] - start[0]) <= 5
                    and abs(last["args"]["y"] - start[1]) <= 5):
                last["args"]["double"] = True
                self._ended = time.monotonic()
            else:
                args = {"x": start[0], "y": start[1],
                        "target": control.element_at(*start) or "recorded click"}
                if name != "left":
                    args["button"] = name
                self._add("click", args, picture, pressed_at)
                self._remember(look)
                if time.monotonic() - pressed_at >= LONG:
                    self._hold(time.monotonic() - pressed_at)
            self._clicked = time.monotonic()

    def _surroundings(self, x, y) -> str:
        """How the place looks right now, to wait for the same when replaying."""
        point = self._grid(int(x), int(y))
        if not point:
            return ""
        try:
            return lookalike.take(control.grab(), *point)
        except Exception:  # capture raises platform-specific errors
            log.debug("Could not look at the clicked place", exc_info=True)
            return ""

    def _remember(self, look: str) -> None:
        if self.steps and look:
            self.steps[-1]["look"] = look

    def _hold(self, seconds: float) -> None:
        if self.steps:
            self.steps[-1]["held"] = round(seconds, 3)

    def _on_scroll(self, x, y, dx, dy) -> None:
        point = self._grid(int(x), int(y))
        if not point or not dy or _own(x, y):
            return
        notches = -1 if dy > 0 else 1  # the tool counts down as positive
        with self._lock:
            last = self.steps[-1] if self.steps else None
            if (last and last["tool"] == "scroll" and time.monotonic() - self._ended < 0.15
                    and abs(last["args"]["notches"] + notches) <= 30
                    and last["args"]["notches"] * notches > 0):
                last["args"]["notches"] += notches
                self._ended = time.monotonic()
            else:
                self._add("scroll", {"x": point[0], "y": point[1], "notches": notches})

    def _on_press(self, key) -> None:
        name = getattr(key, "name", "")
        if name == self._stop_key:
            if not self._over.is_set():
                self._over.set()
                # Not from here: stopping waits for this very listener.
                threading.Thread(target=self._finished, daemon=True).start()
            return
        if modifier := _MODIFIERS.get(name):
            self._alone = modifier if not self._held else ""
            self._held.add(modifier)
            return
        self._alone = ""
        character = getattr(key, "char", None)
        if name == "space":
            character = " "
        # With Ctrl held the character is a control code: the key itself is what counts.
        code = getattr(key, "vk", None)
        if self._held - {"shift"} and code and (48 <= code <= 57 or 65 <= code <= 90):
            character = chr(code).lower()
        with self._lock:
            typed = character and character.isprintable() and not self._held - {"shift"}
            # AltGr writes characters on many keyboards, but arrives as Ctrl and Alt.
            typed = typed or bool(character and character.isprintable()
                                  and {"ctrl", "alt"} <= self._held)
            if typed:
                self._type(character)
                return
            if name == "backspace" and not self._held and self._erase():
                return
            wanted = name if name in NAMED_KEYS else (character or "").lower()
            if wanted in NAMED_KEYS or (len(wanted) == 1 and wanted.isalnum()):
                keys = [one for one in ("ctrl", "alt", "shift", "cmd") if one in self._held]
                self._add("press_keys", {"keys": [*keys, wanted]})

    def _on_release(self, key) -> None:
        if modifier := _MODIFIERS.get(getattr(key, "name", "")):
            self._held.discard(modifier)
            if modifier == "cmd" and self._alone == "cmd":  # the Windows key by itself
                with self._lock:
                    self._add("press_keys", {"keys": ["cmd"]})
            self._alone = ""

    def _type(self, character: str) -> None:
        if self.steps and self.steps[-1]["tool"] == "type_text":
            now = time.monotonic()
            self.steps[-1]["args"]["text"] += character
            self.steps[-1]["gaps"].append(round(now - self._ended, 3))  # the typing rhythm
            self._ended = now
        else:
            before = len(self.steps)
            self._add("type_text", {"text": character})
            if len(self.steps) > before:
                self.steps[-1]["gaps"] = []

    def _erase(self) -> bool:
        """A backspace right after typing only takes the typed letter back."""
        if not self.steps or self.steps[-1]["tool"] != "type_text":
            return False
        args = self.steps[-1]["args"]
        args["text"] = args["text"][:-1]
        del self.steps[-1]["gaps"][-1:]
        self._ended = time.monotonic()
        if not args["text"]:
            self.steps.pop()
            self.pictures.pop()
        return True


def _own(x, y) -> bool:
    """Whether the point is on one of MeMo's own windows, which are not recorded."""
    return sys.platform == "win32" and winapi.own_at(int(x), int(y))


def describe(step: dict[str, Any]) -> str:
    args = step["args"]
    match step["tool"]:
        case "click":
            kind = "Double-click" if args.get("double") else "Click"
            button = f" with the {args['button']} button" if args.get("button") else ""
            target = args["target"]
            named = "" if target == "recorded click" else f" on “{target}”"
            return f"{kind}{button}{named} at x={args['x']} y={args['y']}"
        case "drag":
            return f"Drag from x={args['x']} y={args['y']} to x={args['to_x']} y={args['to_y']}"
        case "scroll":
            way = "down" if args["notches"] > 0 else "up"
            return (f"Scroll {way} {abs(args['notches'])} notches "
                    f"at x={args['x']} y={args['y']}")
        case "type_text":
            return f"Type “{args['text']}”"
    return f"Press {'+'.join(args.get('keys', []))}"


def waits(steps: list[dict[str, Any]]) -> list[float]:
    """The seconds waited before each step."""
    found, last = [], 0.0
    for step in steps:
        at = step.get("at")
        if (pause := step.get("pause")) is None:
            pause = max(0.0, at - last) if at is not None else 0.0
        found.append(float(pause))
        last = at if at is not None else last
    return found


def timed(steps: list[dict[str, Any]]) -> list[str]:
    """Each step in words, after the time waited before it."""
    found = []
    for step, wait in zip(steps, waits(steps), strict=True):
        held = f" (held {step['held']:.1f} s)" if step.get("held") else ""
        before = f"after {wait:.1f} s: " if wait >= 0.1 else ""
        found.append(f"{before}{describe(step)}{held}")
    return found


def instructions(title: str, steps: list[dict[str, Any]]) -> str:
    numbered = "\n".join(f"{n}. {line}" for n, line in enumerate(timed(steps), 1))
    return (
        "I showed you a task by doing it myself while you watched. Do exactly the same now: "
        "every step below, one at a time, in this order, adding and skipping nothing. "
        "Where a step says to do it after some seconds, wait that long first. "
        "Positions are on your 0 to 1000 grid. If the screen differs from the pictures, "
        "act on the same thing where it is now, and check the screen after each step.\n"
        f"Task: {title}\n{numbered}"
    )


def pictures_for_model(
    steps: list[dict[str, Any]], pictures: list[Any]
) -> list[tuple[str, str]]:
    """A few of the recorded pictures, the clicked point ringed, as (caption, data URL)."""
    from PIL import ImageDraw

    clicks = [i for i, step in enumerate(steps) if step["tool"] in ("click", "drag")]
    chosen = clicks or list(range(len(steps)))
    if len(chosen) > PICTURES:  # spread over the whole task, the first and last included
        chosen = [chosen[round(n * (len(chosen) - 1) / (PICTURES - 1))] for n in range(PICTURES)]
    found = []
    for index in chosen:
        image = pictures[index]
        if image is None:
            continue
        image = image.copy()
        args = steps[index]["args"]
        if "x" in args:
            x = args["x"] * image.width / control.GRID
            y = args["y"] * image.height / control.GRID
            ImageDraw.Draw(image).ellipse((x - 14, y - 14, x + 14, y + 14), outline="red", width=3)
        data = io.BytesIO()
        image.save(data, "JPEG", quality=75)
        url = "data:image/jpeg;base64," + base64.b64encode(data.getvalue()).decode()
        found.append((f"The screen before step {index + 1} (the red ring is where I acted):", url))
    return found
