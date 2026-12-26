"""Global keyboard shortcuts. Needs a desktop session; without one it does nothing."""

import logging
from collections.abc import Callable

log = logging.getLogger(__name__)

MODIFIERS = ("ctrl", "alt", "shift", "cmd")
NAMED = ("space", "enter", "tab", "esc", "home", "end", "page_up", "page_down", "insert")


def parse(text: str) -> str:
    """"Ctrl+Alt+M" as pynput writes it; "" when it is not a usable shortcut."""
    keys = [part.strip().lower() for part in text.split("+") if part.strip()]
    if len(keys) < 2 or keys[0] not in MODIFIERS or keys[-1] in MODIFIERS:
        return ""
    found = []
    for key in keys:
        if len(key) == 1:
            found.append(key)
        elif key in MODIFIERS or key in NAMED or (key[0] == "f" and key[1:].isdigit()):
            found.append(f"<{key}>")
        else:
            return ""
    return "+".join(found) if len(set(found)) == len(found) else ""


class Hotkeys:
    def __init__(self) -> None:
        self._listener = None
        self._wanted: dict[str, Callable[[], None]] = {}
        self.error = ""

    def set(self, wanted: dict[str, Callable[[], None]]) -> None:
        """Listen for exactly these; nothing happens when they are unchanged."""
        if set(wanted) == set(self._wanted):
            self._wanted.update(wanted)
            return
        self.stop()
        self._wanted = dict(wanted)
        if not wanted:
            return
        try:
            from pynput import keyboard

            self._listener = keyboard.GlobalHotKeys(
                {combo: lambda combo=combo: self._wanted[combo]() for combo in wanted}
            )
            self._listener.start()
            self.error = ""
        except Exception as error:  # no display, or the desktop does not allow it
            log.warning("Global shortcuts are not available", exc_info=True)
            self.error = str(error)[:200]

    def stop(self) -> None:
        if self._listener:
            self._listener.stop()
        self._listener, self._wanted = None, {}
