"""Global keyboard shortcuts. Needs a desktop session; without one it does nothing."""

import logging
from collections.abc import Callable

log = logging.getLogger(__name__)

MODIFIERS = ("ctrl", "alt", "shift", "cmd")
NAMED = ("space", "enter", "tab", "esc", "home", "end", "page_up", "page_down", "insert")
Action = Callable[[], None]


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
    """Each shortcut runs one action when pressed and, optionally, another when let go."""

    def __init__(self) -> None:
        self._listener = None
        self._wanted: dict[str, tuple[Action, Action | None]] = {}
        self.error = ""

    def set(self, wanted: dict[str, tuple[Action, Action | None]]) -> None:
        """Listen for exactly these; nothing happens when they are unchanged."""
        if set(wanted) == set(self._wanted):
            self._wanted.update(wanted)
            return
        self.stop()
        if not wanted:
            return
        self._wanted = dict(wanted)
        try:
            from pynput import keyboard

            combos = {combo: frozenset(keyboard.HotKey.parse(combo)) for combo in wanted}
            held: set = set()
            active: set[str] = set()

            def press(key) -> None:
                held.add(listener.canonical(key))
                for combo, keys in combos.items():
                    if keys <= held and combo not in active:
                        active.add(combo)
                        self._wanted[combo][0]()

            def release(key) -> None:
                key = listener.canonical(key)
                held.discard(key)
                for combo in [one for one in active if key in combos[one]]:
                    active.discard(combo)
                    if done := self._wanted[combo][1]:
                        done()

            listener = self._listener = keyboard.Listener(on_press=press, on_release=release)
            listener.start()
            self.error = ""
        except Exception as error:  # no display, or the desktop does not allow it
            log.warning("Global shortcuts are not available", exc_info=True)
            self.error = str(error)[:200]

    def stop(self) -> None:
        if self._listener:
            self._listener.stop()
        self._listener, self._wanted = None, {}
