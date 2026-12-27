"""Keyboard and media control. Windows uses pynput; Linux (X11) uses xdotool."""

import asyncio
import contextvars
import time

from memo.tools.base import Args, Risk, Tool, ToolError, obj
from memo.tools.process import current_os, run_process

# While a recording plays: the seconds between one typed character and the next.
GAPS: contextvars.ContextVar[tuple] = contextvars.ContextVar("gaps", default=())
MODIFIERS = {"ctrl", "alt", "shift", "cmd"}
NAMED_KEYS = {
    "enter": "Return",
    "tab": "Tab",
    "esc": "Escape",
    "space": "space",
    "backspace": "BackSpace",
    "delete": "Delete",
    "up": "Up",
    "down": "Down",
    "left": "Left",
    "right": "Right",
    "home": "Home",
    "end": "End",
    "page_up": "Page_Up",
    "page_down": "Page_Down",
    **{f"f{number}": f"F{number}" for number in range(1, 13)},
}
MEDIA = {
    "play_pause": ("media_play_pause", "XF86AudioPlay"),
    "next": ("media_next", "XF86AudioNext"),
    "previous": ("media_previous", "XF86AudioPrev"),
    "mute": ("media_volume_mute", "XF86AudioMute"),
    "volume_up": ("media_volume_up", "XF86AudioRaiseVolume"),
    "volume_down": ("media_volume_down", "XF86AudioLowerVolume"),
}


def parse_keys(keys: list[str]) -> list[str]:
    """Validate a key combination such as ["ctrl", "c"]."""
    keys = [key.lower() for key in keys]
    if not keys:
        raise ToolError("No keys given.")
    for key in keys:
        if not (key in MODIFIERS or key in NAMED_KEYS or (len(key) == 1 and key.isalnum())):
            raise ToolError(f"Unknown key '{key}'.")
    return keys


def _pynput_press(keys: list[str]) -> None:
    from pynput.keyboard import Controller, Key

    codes = [getattr(Key, key) if len(key) > 1 else key for key in keys]
    keyboard = Controller()
    pressed = []
    try:
        for code in codes:
            keyboard.press(code)
            pressed.append(code)
    finally:
        for code in reversed(pressed):
            keyboard.release(code)


def _pynput_type(text: str) -> None:
    from pynput.keyboard import Controller

    keyboard = Controller()
    gaps = GAPS.get()
    if len(gaps) != len(text) - 1:
        keyboard.type(text)
        return
    for character, gap in zip(text, (0, *gaps), strict=True):
        time.sleep(gap)
        keyboard.type(character)


async def press_keys(args: Args) -> str:
    keys = parse_keys(args["keys"])
    if current_os() == "linux":
        names = {"cmd": "super", **NAMED_KEYS}
        await run_process(["xdotool", "key", "+".join(names.get(key, key) for key in keys)])
    else:
        await asyncio.to_thread(_pynput_press, keys)
    return f"Pressed {'+'.join(keys)}."


async def type_text(args: Args) -> str:
    if current_os() == "linux":
        text, gaps = args["text"], GAPS.get()
        if len(gaps) != len(text) - 1:
            await run_process(["xdotool", "type", "--", text])
        else:
            for character, gap in zip(text, (0, *gaps), strict=True):
                await asyncio.sleep(gap)
                await run_process(["xdotool", "type", "--", character])
    else:
        await asyncio.to_thread(_pynput_type, args["text"])
    return "Typed the text into the active window."


async def media_control(args: Args) -> str:
    pynput_name, x_name = MEDIA[args["action"]]
    if current_os() == "linux":
        await run_process(["xdotool", "key", x_name])
    else:
        await asyncio.to_thread(_pynput_press, [pynput_name])
    return f"Sent {args['action']}."


# Typing and shortcuts can start any program (for example through the Run dialog),
# so they carry the same risk as running a command.
TOOLS = [
    Tool(
        "type_text",
        "Type text into the window that is currently active on the computer.",
        obj(["text"], text={"type": "string"}),
        Risk.HIGH,
        type_text,
    ),
    Tool(
        "press_keys",
        'Press a keyboard shortcut in the active window, for example ["ctrl", "s"]. '
        "Modifiers: ctrl, alt, shift, cmd (the Windows key).",
        obj(["keys"], keys={"type": "array", "items": {"type": "string"}}),
        Risk.HIGH,
        press_keys,
    ),
    Tool(
        "media",
        "Play or pause, skip, mute, or turn the volume up or down.",
        obj(["action"], action={"type": "string", "enum": list(MEDIA)}),
        Risk.LOW,
        media_control,
    ),
]
