"""Where the mouse pointer is, and the copy shortcut for programs without a selection API."""

import logging
import shutil
import subprocess
import time

log = logging.getLogger(__name__)


def position() -> tuple[int, int]:
    """(0, 0) when it cannot be told."""
    try:
        if shutil.which("xdotool"):
            out = subprocess.run(["xdotool", "getmouselocation"], capture_output=True, text=True,
                                 timeout=2, check=True).stdout
            found = dict(part.split(":", 1) for part in out.split())
            return int(found["x"]), int(found["y"])
        from pynput import mouse

        x, y = mouse.Controller().position
        return int(x), int(y)
    except Exception:  # no display, or the desktop does not tell
        log.debug("The pointer position is not known", exc_info=True)
        return 0, 0


def press_copy() -> None:
    """Ctrl+C in the program in front, so its selection reaches the clipboard."""
    from pynput import keyboard

    keys = keyboard.Controller()
    # The shortcut that brought us here may still be held down.
    for key in (keyboard.Key.alt, keyboard.Key.shift):
        keys.release(key)
    with keys.pressed(keyboard.Key.ctrl):
        keys.tap("c")
    time.sleep(0.2)
