"""Operate the computer like a person: look at the screen, then use the mouse and keyboard.

Positions are given on a 0 to 1000 grid over one monitor, whatever its size. The user
picks that monitor in Settings, and the model can move to another during a request.
Pushing the mouse into the top left corner of a monitor stops MeMo.
"""

import asyncio
import base64
import io
import re
import subprocess
import sys
from dataclasses import replace
from pathlib import Path

from memo.system import textfinder
from memo.tools import risk
from memo.tools.base import Args, Risk, Tool, ToolError, obj
from memo.tools.process import current_os

GRID = 1000
MAX_SIDE = 1280  # larger pictures only make the model slower
CORNER = 5  # pixels
SNAP = 0.12  # how far, as part of the screen, a click moves onto the text it names
# After one of these the model is shown the screen again.
SEEING = frozenset(
    {"look_at_screen", "switch_monitor", "click", "click_text", "scroll", "drag", "wait", "type_text",  # noqa: E501
     "press_keys", "open_app", "open_url", "wait_for_change"}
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


def screen_label() -> str:
    """Which monitor a picture shows, worth saying only when there are several."""
    try:
        count = len(monitors())
    except Exception:  # mss raises platform-specific errors
        return ""
    return f" (monitor {chosen(count)} of {count})" if count > 1 else ""


def pixel(x: int, y: int, monitor: dict[str, int]) -> tuple[int, int]:
    """Where a point of the grid is on the screen."""
    return (
        monitor["left"] + round(x * (monitor["width"] - 1) / GRID),
        monitor["top"] + round(y * (monitor["height"] - 1) / GRID),
    )


def capture_url() -> str:
    """The screen now, shrunk, as a data URL."""
    import mss
    from PIL import Image

    area = current_monitor()
    with mss.MSS() as screen:
        shot = screen.grab(area)
    image = Image.frombytes("RGB", shot.size, shot.rgb)
    image.thumbnail((MAX_SIDE, MAX_SIDE))
    data = io.BytesIO()
    image.save(data, "JPEG", quality=80)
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


def hands_free(tools: dict[str, Tool], on: bool) -> dict[str, Tool]:
    """With autopilot on, only the critical steps of operating the screen still ask."""
    if not on:
        return tools
    def judged(name: str):
        return lambda args: assess(name, args)[0]

    risks = {name: judged(name) for name in ("click", "click_text", "drag", "type_text", "press_keys")}  # noqa: E501
    for name in ("look_at_screen", "wait_for_change", "see_screen", "scroll"):
        risks[name] = lambda args: Risk.LOW
    return {
        name: replace(tool, risk=risks[name]) if name in risks else tool
        for name, tool in tools.items()
    }


# Opening one of these can end the session or damage the system.
_HARMFUL_APPS = re.compile(r"\b(?:shutdown|poweroff|reboot|halt|logoff|format|mkfs|rm)\b",
                           re.IGNORECASE)
_ALWAYS_ASK = frozenset({"use_plugin", "sandbox_run"})  # they run code MeMo cannot judge


def _critical(tool: Tool, args: Args) -> bool:
    if tool.name in ("click", "click_text", "drag", "type_text", "press_keys"):
        return assess(tool.name, args)[0] >= Risk.HIGH
    if tool.name in ("open_app", "launch_app"):
        name = str(args.get("name", ""))
        return bool(risk.CRITICAL.search(name) or risk.is_sensitive(name)
                    or _HARMFUL_APPS.search(name))
    return tool.name in _ALWAYS_ASK or tool.risk_for(args) >= Risk.HIGH


def only_critical(tools: dict[str, Tool], on: bool) -> dict[str, Tool]:
    """With "do not ask" on, everything runs at once except what is critical."""
    if not on:
        return tools

    def judged(tool: Tool):
        return lambda args: Risk.HIGH if _critical(tool, args) else Risk.LOW

    return {name: replace(tool, risk=judged(tool)) for name, tool in tools.items()}


def _mouse(action: str, points: list[tuple[int, int]], button: str, count: int) -> None:
    if current_os() == "linux":
        number = {"left": "1", "middle": "2", "right": "3"}[button]
        _xdotool("mousemove", *map(str, points[0]))
        if action == "click":
            _xdotool("click", "--repeat", str(count), number)
        else:
            _xdotool("mousedown", number)
            _xdotool("mousemove", *map(str, points[1]))
            _xdotool("mouseup", number)
        return
    from pynput.mouse import Button, Controller

    mouse = Controller()
    mouse.position = points[0]
    if action == "click":
        mouse.click(getattr(Button, button), count)
    else:
        mouse.press(Button.left)
        mouse.position = points[1]
        mouse.release(Button.left)


def _wheel(point: tuple[int, int], notches: int) -> None:
    if current_os() == "linux":
        _xdotool("mousemove", *map(str, point))
        _xdotool("click", "--repeat", str(abs(notches)), "5" if notches > 0 else "4")
        return
    from pynput.mouse import Controller

    mouse = Controller()
    mouse.position = point
    mouse.scroll(0, -notches)


async def _act(function, *args) -> None:
    try:
        await asyncio.to_thread(function, *args)
    except Exception as error:  # every system has its own errors
        raise ToolError("Could not use the mouse.") from error


async def look_at_screen(args: Args) -> str:
    return "The screen is shown to you next."


async def switch_monitor(args: Args) -> str:
    global _switched
    count = len(await asyncio.to_thread(monitors))
    if args["number"] > count:
        raise ToolError(f"There are only {count} monitors.")
    _switched = args["number"]
    return f"Now using monitor {_switched} of {count}."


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
    await _act(_mouse, "click", [point], button, 2 if args.get("double") else 1)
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
    await _act(_mouse, "drag", points, "left", 1)
    return f"Dragged {args['target']}."


async def scroll(args: Args) -> str:
    check_takeover()
    point = pixel(args["x"], args["y"], await asyncio.to_thread(current_monitor))
    await _act(_wheel, point, args["notches"])
    return "Scrolled."


async def wait(args: Args) -> str:
    check_takeover()
    await asyncio.sleep(args["seconds"])
    return "Waited."


async def wait_for_change(args: Args) -> str:
    from memo.tools import watch

    check_takeover()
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
        "See the screen as it is now. Do this before operating anything on it.",
        obj(),
        Risk.MEDIUM,
        look_at_screen,
    ),
    Tool(
        "switch_monitor",
        "Move to another monitor (1, 2, …) when what you need is not on the one shown.",
        obj(["number"], number={"type": "integer", "minimum": 1, "maximum": 8}),
        Risk.LOW,
        switch_monitor,
    ),
    Tool(
        "click",
        "Click on the screen. x and y go from 0 (left, top) to 1000 (right, bottom). "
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
        "Wait for something on the screen to finish loading.",
        obj(["seconds"], seconds={"type": "integer", "minimum": 1, "maximum": 30}),
        Risk.LOW,
        wait,
    ),
    Tool(
        "wait_for_change",
        "Watch the screen until something changes, such as a download finishing or a "
        "reply arriving. Use it instead of looking again and again.",
        obj(["seconds"], seconds={"type": "integer", "minimum": 1, "maximum": 600}),
        Risk.LOW,
        wait_for_change,
    ),
]
