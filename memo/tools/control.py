"""Operate the computer like a person: look at the screen, then use the mouse and keyboard.

Positions are given on a 0 to 1000 grid over one monitor, whatever its size. The user
picks that monitor in Settings, and the model can move to another during a request.
Pushing the mouse into the top left corner of a monitor stops MeMo.
"""

import asyncio
import base64
import contextvars
import io
import re
import subprocess
import sys
import threading
import time
from dataclasses import replace
from pathlib import Path

from memo.system import textfinder, winapi
from memo.tools import risk
from memo.tools.base import Args, Risk, Tool, ToolError, obj
from memo.tools.process import current_os

GRID = 1000
# While a recording plays: how long the mouse button stays down, in seconds.
HELD: contextvars.ContextVar[float] = contextvars.ContextVar("held", default=0.0)
MAX_SIDE = 1280  # larger pictures only make the model slower
CORNER = 5  # pixels
FRESH = 0.12  # seconds: a picture just taken is used again instead of taking another
SNAP = 0.12  # how far, as part of the screen, a click moves onto the text it names
# After one of these the model is shown the screen again.
SEEING = frozenset(
    {"look_at_screen", "click", "click_text", "scroll", "drag", "wait", "type_text",
     "press_keys", "open_app", "open"}
)


class Stopped(ToolError):
    """The user took over."""


def monitors() -> list[dict[str, int]]:
    """Every monitor, numbered from 1 in the system's order."""
    import mss

    with mss.MSS() as screen:
        return [dict(found) for found in screen.monitors[1:]]  # 0 is all of them joined


_preferred = 1  # the user's choice
_switched: int | None = None  # where the current request has moved to


def prefer(number: int) -> None:
    global _preferred
    _preferred = number


def reset_monitor() -> None:
    """Each request starts on the monitor the user chose."""
    global _switched
    _switched = None


def chosen(count: int) -> int:
    """The monitor in use; the first one if the choice has been unplugged."""
    number = _switched or _preferred
    return number if 1 <= number <= count else 1


def current_monitor() -> dict[str, int]:
    found = monitors()
    return found[chosen(len(found)) - 1]


def picture_size(width: int, height: int) -> tuple[int, int]:
    """How large the model sees a screen of this size."""
    ratio = min(1, MAX_SIDE / max(width, height, 1))
    return round(width * ratio), round(height * ratio)


def screen_label() -> str:
    """The exact measures of the screen a picture shows, and how to point at it."""
    try:
        found = monitors()
    except Exception:  # mss raises platform-specific errors
        return ""
    number = chosen(len(found))
    area = found[number - 1]
    width, height = area["width"], area["height"]
    facts = [f"monitor {number} of {len(found)}"] if len(found) > 1 else []
    facts.append(f"{width}×{height} real pixels")
    if sys.platform == "win32":
        zoom = winapi.monitor_scale(area["left"] + width // 2, area["top"] + height // 2)
        facts.append(f"Windows scaling {round(zoom * 100)}%")
    shown = "×".join(map(str, picture_size(width, height)))
    return (f" ({', '.join(facts)}, pictured at {shown}. x and y of click are not pixels: they "
            f"go from 0 to {GRID} across and down this picture, as the small ruler marks added "
            "on its top and left edges show)")


def ruled(image):
    """A copy of the picture with the click grid marked along the top and left edges."""
    from PIL import ImageDraw

    image = image.copy()
    draw = ImageDraw.Draw(image)
    halo = {"fill": "white", "stroke_width": 2, "stroke_fill": "black"}
    for value in range(100, GRID, 100):
        x = value * (image.width - 1) / GRID
        y = value * (image.height - 1) / GRID
        draw.line((x, 0, x, 7), fill="magenta", width=2)
        draw.line((0, y, 7, y), fill="magenta", width=2)
        draw.text((x + 3, 1), str(value), **halo)
        draw.text((9, y - 6), str(value), **halo)
    return image


def pixel(x: int, y: int, monitor: dict[str, int]) -> tuple[int, int]:
    """Where a point of the grid is on the screen."""
    return (
        monitor["left"] + round(x * (monitor["width"] - 1) / GRID),
        monitor["top"] + round(y * (monitor["height"] - 1) / GRID),
    )


_grabbers = threading.local()  # one screen reader per thread, opened once
_last: tuple = (0.0, None, None)  # when, which area, and the picture


def grab(fresh: bool = True):
    """The chosen monitor as a PIL image; with fresh=False, one just taken will do."""
    global _last
    import mss
    from PIL import Image

    area = current_monitor()
    taken, where, image = _last
    if not fresh and where == area and time.monotonic() - taken < FRESH:
        return image
    screen = getattr(_grabbers, "screen", None)
    if screen is None:
        screen = _grabbers.screen = mss.MSS()
    try:
        shot = screen.grab(area)
    except Exception:  # a changed screen setup: open the reader again next time
        _grabbers.screen = None
        screen.close()
        raise
    # Read the pixels as they are: converting them first costs more than the grab.
    image = Image.frombuffer("RGB", shot.size, bytes(shot.bgra), "raw", "BGRX", 0, 1)
    _last = (time.monotonic(), area, image)
    return image


def capture_url() -> str:
    """The screen now, shrunk, as a data URL."""
    from PIL import Image

    image = grab(fresh=False)
    if max(image.size) > MAX_SIDE:
        size = picture_size(*image.size)
        image = image.resize(size, Image.Resampling.BILINEAR, reducing_gap=2)
    data = io.BytesIO()
    ruled(image).save(data, "JPEG", quality=80)
    return "data:image/jpeg;base64," + base64.b64encode(data.getvalue()).decode()


def _xdotool(*args: str) -> str:
    return subprocess.run(
        ["xdotool", *args], capture_output=True, text=True, check=True, timeout=10
    ).stdout


def _pointer() -> tuple[int, int]:
    if current_os() == "linux":
        values = dict(line.split("=") for line in _xdotool("getmouselocation", "--shell").split())
        return int(values["X"]), int(values["Y"])
    from pynput.mouse import Controller

    return tuple(map(int, Controller().position))


def check_takeover() -> None:
    try:
        x, y = _pointer()
        corners = [(found["left"], found["top"]) for found in monitors()]
    except Exception:  # no pointer to read: nothing to go by
        return
    if any(0 <= x - left <= CORNER and 0 <= y - top <= CORNER for left, top in corners):
        raise Stopped("The user moved the mouse to the corner to stop.")


def _window_program(window: str) -> str:
    """The class of a window; its program's name where xdotool is too old to tell."""
    try:
        return _xdotool("getwindowclassname", window).strip()
    except subprocess.CalledProcessError:  # the command is new in xdotool 3.2021
        pid = int(_xdotool("getwindowpid", window))
        return Path(f"/proc/{pid}/comm").read_text(encoding="utf-8").strip()


def active_window() -> str:
    """The program and title of the window that gets the typing, or "" if unknown."""
    try:
        if sys.platform == "win32":
            import ctypes
            from ctypes import wintypes

            user, kernel = ctypes.windll.user32, ctypes.windll.kernel32
            window = user.GetForegroundWindow()
            title = ctypes.create_unicode_buffer(256)
            user.GetWindowTextW(window, title, 256)
            process = wintypes.DWORD()
            user.GetWindowThreadProcessId(window, ctypes.byref(process))
            handle = kernel.OpenProcess(0x1000, False, process)  # may only read its name
            path = ctypes.create_unicode_buffer(512)
            length = wintypes.DWORD(512)
            kernel.QueryFullProcessImageNameW(handle, 0, path, ctypes.byref(length))
            kernel.CloseHandle(handle)
            program = path.value.rsplit("\\", 1)[-1].removesuffix(".exe")
            return f"{program}\n{title.value}".lower() if program else ""
        if current_os() == "linux":
            window = _xdotool("getactivewindow").strip()
            program = _window_program(window)
            return f"{program}\n{_xdotool('getwindowname', window).strip()}".lower()
    except Exception:  # an unknown window counts as a risky one
        return ""
    return ""


def element_at(x: int, y: int) -> str:
    """On Windows, the text of the classic control at a point of the grid, else "".

    Browsers and most modern programs draw their own buttons, which this cannot read.
    """
    if sys.platform != "win32":
        return ""
    try:
        import ctypes
        from ctypes import wintypes

        user = ctypes.windll.user32
        user.WindowFromPoint.argtypes = [wintypes.POINT]
        user.WindowFromPoint.restype = wintypes.HWND
        window = user.WindowFromPoint(wintypes.POINT(*pixel(x, y, current_monitor())))
        text = ctypes.create_unicode_buffer(256)
        user.GetWindowTextW(window, text, 256)
        return text.value
    except Exception:  # only an extra sign; the others still apply
        return ""


def assess(name: str, args: Args) -> risk.Verdict:
    """The risk of an operation on the screen, and the sign that gave it away."""
    if name == "click_text":
        return risk.click(str(args.get("text", "")), active_window())
    if name in ("click", "drag"):
        ends = [("x", "y"), ("to_x", "to_y")][: 2 if name == "drag" else 1]
        element = " ".join(
            element_at(args[x], args[y]) for x, y in ends if x in args and y in args
        )
        return risk.click(str(args.get("target", "")), active_window(), element)
    if name == "press_keys":
        return risk.keys(args.get("keys", []), active_window())
    if name == "type_text":
        return risk.typing(str(args.get("text", "")), active_window())
    return risk.SAFE


def reason(name: str, args: Args) -> str:
    """Why a step is critical, as a short code for the question on screen."""
    return assess(name, args)[1]


# Opening one of these can end the session or damage the system.
_HARMFUL_APPS = re.compile(r"\b(?:shutdown|poweroff|reboot|halt|logoff|format|mkfs|rm)\b",
                           re.IGNORECASE)


def _critical(tool: Tool, args: Args) -> bool:
    if tool.name in ("click", "click_text", "drag", "type_text", "press_keys"):
        return assess(tool.name, args)[0] >= Risk.HIGH
    if tool.name == "open_app":
        name = str(args.get("name", ""))
        return bool(risk.CRITICAL.search(name) or risk.is_sensitive(name)
                    or _HARMFUL_APPS.search(name))
    return tool.risk_for(args) >= Risk.HIGH


# How much MeMo asks: before every risky step, only before the critical steps of
# operating the screen, or only before anything critical at all.
ASK = ("every", "screen", "critical")


def ask_before(tools: dict[str, Tool], mode: str) -> dict[str, Tool]:
    """The tools with their risk adjusted to how much the user wants to be asked."""
    if mode == "every":
        return tools

    def on_screen(name: str):
        return lambda args: assess(name, args)[0]

    def critical(tool: Tool):
        return lambda args: Risk.HIGH if _critical(tool, args) else Risk.LOW

    if mode == "critical":
        return {name: replace(tool, risk=critical(tool)) for name, tool in tools.items()}
    risks = {name: on_screen(name)
             for name in ("click", "click_text", "drag", "type_text", "press_keys")}
    for name in ("look_at_screen", "scroll"):
        risks[name] = lambda args: Risk.LOW
    return {
        name: replace(tool, risk=risks[name]) if name in risks else tool
        for name, tool in tools.items()
    }


def _mouse(action: str, points: list[tuple[int, int]], button: str, count: int,
           held: float = 0.0) -> None:
    if current_os() == "linux":
        number = {"left": "1", "middle": "2", "right": "3"}[button]
        _xdotool("mousemove", *map(str, points[0]))
        if action == "drag":
            _xdotool("mousedown", number)
            for point in _path(points, held):
                _xdotool("mousemove", *map(str, point))
            _xdotool("mouseup", number)
        elif held:
            _xdotool("mousedown", number)
            time.sleep(held)
            _xdotool("mouseup", number)
        else:
            _xdotool("click", "--repeat", str(count), number)
        return
    from pynput.mouse import Button, Controller

    mouse = Controller()
    mouse.position = points[0]
    if action == "drag":
        mouse.press(Button.left)
        for point in _path(points, held):
            mouse.position = point
        mouse.release(Button.left)
    elif held:
        mouse.press(getattr(Button, button))
        time.sleep(held)
        mouse.release(getattr(Button, button))
    else:
        mouse.click(getattr(Button, button), count)


def _path(points: list[tuple[int, int]], seconds: float):
    """The points of a drag, spread over the time it took; only the end when not timed."""
    (x, y), (to_x, to_y) = points
    moves = max(1, round(seconds * 60))
    for move in range(1, moves + 1):
        if seconds:
            time.sleep(seconds / moves)
        yield round(x + (to_x - x) * move / moves), round(y + (to_y - y) * move / moves)


def _wheel(point: tuple[int, int], notches: int) -> None:
    if current_os() == "linux":
        _xdotool("mousemove", *map(str, point))
        _xdotool("click", "--repeat", str(abs(notches)), "5" if notches > 0 else "4")
        return
    from pynput.mouse import Controller

    mouse = Controller()
    mouse.position = point
    mouse.scroll(0, -notches)


def hover(x: int, y: int) -> None:
    """Put the pointer on a grid point without pressing anything."""
    from pynput.mouse import Controller

    Controller().position = pixel(x, y, current_monitor())


async def _act(function, *args) -> None:
    try:
        await asyncio.to_thread(function, *args)
    except Exception as error:  # every system has its own errors
        raise ToolError("Could not use the mouse.") from error


async def look_at_screen(args: Args) -> str:
    global _switched
    if "monitor" in args:
        count = len(await asyncio.to_thread(monitors))
        if args["monitor"] > count:
            raise ToolError(f"There are only {count} monitors.")
        _switched = args["monitor"]
    return "The screen is shown to you next."


def snapped(point: tuple[int, int], target: str, monitor: dict[str, int]) -> tuple[int, int]:
    """The middle of the element named like the target, when it is close to the point."""
    query = textfinder.wanted_text(target)
    named = [box for box in textfinder.elements() if textfinder.score(query, box.text) == 3]
    if not named:
        return point
    x, y = point
    near = min(named, key=lambda box: (box.center[0] - x) ** 2 + (box.center[1] - y) ** 2)
    cx, cy = near.center
    inside = (abs(cx - x) <= monitor["width"] * SNAP and abs(cy - y) <= monitor["height"] * SNAP)
    return (cx, cy) if inside else point


async def click(args: Args) -> str:
    check_takeover()
    monitor = await asyncio.to_thread(current_monitor)
    point = pixel(args["x"], args["y"], monitor)
    point = await asyncio.to_thread(snapped, point, str(args["target"]), monitor)
    button = args.get("button", "left")
    await _act(_mouse, "click", [point], button, 2 if args.get("double") else 1, HELD.get())
    return f"Clicked {args['target']}."


async def click_text(args: Args) -> str:
    check_takeover()
    monitor = await asyncio.to_thread(current_monitor)
    found = await asyncio.to_thread(textfinder.find, args["text"], monitor)
    if not found:
        raise ToolError(f"“{args['text']}” was not found as text on the screen. Look at the "
                        "screen and use click with x and y instead.")
    number = args.get("occurrence", 1)
    if number > len(found):
        raise ToolError(f"It is written only {len(found)} times.")
    button = args.get("button", "left")
    await _act(_mouse, "click", [found[number - 1].center], button,
               2 if args.get("double") else 1)
    more = f" It is written {len(found)} times; this was number {number}." if len(found) > 1 else ""
    return f"Clicked “{found[number - 1].text}”.{more}"


async def drag(args: Args) -> str:
    check_takeover()
    monitor = await asyncio.to_thread(current_monitor)
    points = [
        pixel(args["x"], args["y"], monitor),
        pixel(args["to_x"], args["to_y"], monitor),
    ]
    await _act(_mouse, "drag", points, "left", 1, HELD.get())
    return f"Dragged {args['target']}."


async def scroll(args: Args) -> str:
    check_takeover()
    point = pixel(args["x"], args["y"], await asyncio.to_thread(current_monitor))
    await _act(_wheel, point, args["notches"])
    return "Scrolled."


async def wait(args: Args) -> str:
    from memo.tools import watch

    check_takeover()
    if not args.get("until_change"):
        await asyncio.sleep(args["seconds"])
        return "Waited."
    try:
        moved = await watch.until_changed(args["seconds"])
    except Stopped:
        raise
    except Exception as error:  # mss raises platform-specific errors
        raise ToolError("Could not watch the screen.") from error
    return "The screen changed." if moved else "Nothing on the screen changed."


def careful(name: str):
    return lambda args: max(Risk.MEDIUM, assess(name, args)[0])


_AT = {"type": "integer", "minimum": 0, "maximum": GRID}
_TARGET = {"type": "string"}
TOOLS = [
    Tool(
        "look_at_screen",
        "See the screen as it is now; do this before operating anything on it. Give monitor "
        "(1, 2, …) to move to another one.",
        obj([], monitor={"type": "integer", "minimum": 1, "maximum": 8}),
        Risk.MEDIUM,
        look_at_screen,
    ),
    Tool(
        "click",
        "Click on the screen. x and y go from 0 (left, top) to 1000 (right, bottom), not in "
        "pixels; read them from the ruler marks on the picture and aim at the middle of the thing. "
        "target says what is there, such as the text of the button.",
        obj(
            ["x", "y", "target"],
            x=_AT,
            y=_AT,
            target=_TARGET,
            button={"type": "string", "enum": ["left", "right", "middle"]},
            double={"type": "boolean"},
        ),
        careful("click"),
        click,
    ),
    Tool(
        "click_text",
        "Click exactly on a written label: a button, link, menu item, file or contact name. "
        "Much more accurate than click. text is what is written there, copied exactly; "
        "occurrence picks one when it is written several times (1 is the topmost).",
        obj(
            ["text"],
            text={"type": "string"},
            occurrence={"type": "integer", "minimum": 1, "maximum": 30},
            button={"type": "string", "enum": ["left", "right", "middle"]},
            double={"type": "boolean"},
        ),
        careful("click_text"),
        click_text,
    ),
    Tool(
        "drag",
        "Hold the left button at x, y and release it at to_x, to_y (0 to 1000).",
        obj(["x", "y", "to_x", "to_y", "target"], x=_AT, y=_AT, to_x=_AT, to_y=_AT,
            target=_TARGET),
        careful("drag"),
        drag,
    ),
    Tool(
        "scroll",
        "Turn the mouse wheel at x, y (0 to 1000). Positive notches go down.",
        obj(["x", "y", "notches"], x=_AT, y=_AT,
            notches={"type": "integer", "minimum": -30, "maximum": 30}),
        Risk.MEDIUM,
        scroll,
    ),
    Tool(
        "wait",
        "Wait some seconds for something to load. With until_change=true, watch the screen "
        "and return as soon as it changes, such as when a download finishes or a reply "
        "arrives; use that instead of looking again and again.",
        obj(["seconds"], seconds={"type": "integer", "minimum": 1, "maximum": 600},
            until_change={"type": "boolean"}),
        Risk.LOW,
        wait,
    ),
]
