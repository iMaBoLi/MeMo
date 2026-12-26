"""Volume, system information, screen lock, and power."""

import asyncio
import platform
from datetime import datetime

from memo.tools.base import Args, Risk, Tool, obj
from memo.tools.process import current_os, run_process


def _set_windows_volume(percent: int) -> None:
    import comtypes
    from pycaw.pycaw import AudioUtilities

    comtypes.CoInitialize()  # required in every thread that uses COM
    try:
        AudioUtilities.GetSpeakers().EndpointVolume.SetMasterVolumeLevelScalar(percent / 100, None)
    finally:
        comtypes.CoUninitialize()


async def set_volume(args: Args) -> str:
    percent = args["percent"]
    system = current_os()
    if system == "windows":
        await asyncio.to_thread(_set_windows_volume, percent)
    elif system == "macos":
        await run_process(["osascript", "-e", f"set volume output volume {percent}"])
    else:
        await run_process(["pactl", "set-sink-volume", "@DEFAULT_SINK@", f"{percent}%"])
    return f"Volume set to {percent}%."


async def system_info(args: Args) -> str:
    now = datetime.now().astimezone().strftime("%Y-%m-%d %H:%M %Z")
    return f"System: {platform.system()} {platform.release()}. Local time: {now}."


LOCK = {
    "windows": ["rundll32.exe", "user32.dll,LockWorkStation"],
    "linux": ["loginctl", "lock-session"],
    "macos": ["pmset", "displaysleepnow"],
}
POWER = {
    "windows": {
        "shutdown": ["shutdown", "/s", "/t", "0"],
        "restart": ["shutdown", "/r", "/t", "0"],
    },
    "linux": {"shutdown": ["systemctl", "poweroff"], "restart": ["systemctl", "reboot"]},
    "macos": {
        "shutdown": ["osascript", "-e", 'tell application "System Events" to shut down'],
        "restart": ["osascript", "-e", 'tell application "System Events" to restart'],
    },
}


async def lock_screen(args: Args) -> str:
    await run_process(LOCK[current_os()])
    return "Screen locked."


async def power(args: Args) -> str:
    await run_process(POWER[current_os()][args["action"]])
    return f"The computer will {args['action']}."


TOOLS = [
    Tool(
        "set_volume",
        "Set the computer's speaker volume.",
        obj(["percent"], percent={"type": "integer", "minimum": 0, "maximum": 100}),
        Risk.LOW,
        set_volume,
    ),
    Tool(
        "system_info",
        "Get the operating system and local time.",
        obj(),
        Risk.LOW,
        system_info,
        parallel=True,
    ),
    Tool("lock_screen", "Lock the computer's screen.", obj(), Risk.LOW, lock_screen),
    Tool(
        "power",
        "Shut down or restart the computer.",
        obj(["action"], action={"type": "string", "enum": ["shutdown", "restart"]}),
        Risk.HIGH,
        power,
    ),
]
