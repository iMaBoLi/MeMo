"""Volume, system information, screen lock, and power."""

import asyncio
import platform
from datetime import datetime

from memo.tools.base import Args, Risk, Tool, ToolError, obj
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
        "sleep": ["rundll32.exe", "powrprof.dll,SetSuspendState", "0,1,0"],
        "sign_out": ["shutdown", "/l"],
    },
    "linux": {
        "shutdown": ["systemctl", "poweroff"],
        "restart": ["systemctl", "reboot"],
        "sleep": ["systemctl", "suspend"],
        "sign_out": ["loginctl", "terminate-session", "self"],
    },
    "macos": {
        "shutdown": ["osascript", "-e", 'tell application "System Events" to shut down'],
        "restart": ["osascript", "-e", 'tell application "System Events" to restart'],
        "sleep": ["pmset", "sleepnow"],
        "sign_out": ["osascript", "-e", 'tell application "System Events" to log out'],
    },
}


async def lock_screen(args: Args) -> str:
    await run_process(LOCK[current_os()])
    return "Screen locked."


async def set_brightness(args: Args) -> str:
    percent = args["percent"]
    system = current_os()
    if system == "windows":
        script = (
            "Get-CimInstance -Namespace root/WMI -ClassName WmiMonitorBrightnessMethods | "
            "Invoke-CimMethod -MethodName WmiSetBrightness "
            f"-Arguments @{{Timeout=1; Brightness={percent}}}"
        )
        await run_process(["powershell", "-NoProfile", "-Command", script])
    elif system == "linux":
        await run_process(["brightnessctl", "set", f"{percent}%"])
    else:
        raise ToolError("Setting the brightness is not available on this system.")
    return f"Brightness set to {percent}%."


async def power(args: Args) -> str:
    await run_process(POWER[current_os()][args["action"]])
    return f"The computer will {args['action'].replace('_', ' ')}."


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
    Tool(
        "set_brightness",
        "Set the brightness of the built-in screen.",
        obj(["percent"], percent={"type": "integer", "minimum": 0, "maximum": 100}),
        Risk.LOW,
        set_brightness,
    ),
    Tool("lock_screen", "Lock the computer's screen.", obj(), Risk.LOW, lock_screen),
    Tool(
        "power",
        "Shut down, restart, put to sleep or sign out of the computer.",
        obj(
            ["action"],
            action={"type": "string", "enum": ["shutdown", "restart", "sleep", "sign_out"]},
        ),
        Risk.HIGH,
        power,
    ),
]
