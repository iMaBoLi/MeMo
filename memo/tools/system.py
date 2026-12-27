"""Volume, brightness, system information, screen lock, and power."""

import asyncio
import platform
from datetime import date, datetime

from memo.core import dates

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


async def set_volume(percent: int) -> str:
    system = current_os()
    if system == "windows":
        await asyncio.to_thread(_set_windows_volume, percent)
    else:
        await run_process(["pactl", "set-sink-volume", "@DEFAULT_SINK@", f"{percent}%"])
    return f"Volume set to {percent}%."


async def system_info() -> str:
    today = dates.spoken_date(date.today())
    now = datetime.now().astimezone().strftime("%Y-%m-%d %H:%M %Z")
    return f"System: {platform.system()} {platform.release()}. Local time: {now}. Persian date: {today}."


LOCK = {
    "windows": ["rundll32.exe", "user32.dll,LockWorkStation"],
    "linux": ["loginctl", "lock-session"],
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
}


async def lock_screen() -> str:
    await run_process(LOCK[current_os()])
    return "Screen locked."


async def set_brightness(percent: int) -> str:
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


async def power(action: str) -> str:
    await run_process(POWER[current_os()][action])
    return f"The computer will {action.replace('_', ' ')}."


POWER_ACTIONS = ("shutdown", "restart", "sleep", "sign_out")


async def system(args: Args) -> str:
    action = args["action"]
    if action in ("volume", "brightness"):
        if "percent" not in args:
            raise ToolError("Give the percent.")
        return await (set_volume if action == "volume" else set_brightness)(args["percent"])
    if action == "lock":
        return await lock_screen()
    if action == "info":
        return await system_info()
    return await power(action)


def system_risk(args: Args) -> Risk:
    return Risk.HIGH if args.get("action") in POWER_ACTIONS else Risk.LOW


TOOLS = [
    Tool(
        "system",
        "Set the speaker volume or screen brightness (percent), lock the screen, get the "
        "system and local time (info), or shut down, restart, sleep or sign out.",
        obj(
            ["action"],
            action={"type": "string",
                    "enum": ["volume", "brightness", "lock", "info", *POWER_ACTIONS]},
            percent={"type": "integer", "minimum": 0, "maximum": 100},
        ),
        system_risk,
        system,
    ),
]
