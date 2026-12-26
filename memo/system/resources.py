"""How busy the computer is, for the dashboard. No extra library: /proc or the Windows API."""

import os
import shutil
import sys
from pathlib import Path


def _linux_times() -> tuple[int, int]:
    fields = [int(part) for part in Path("/proc/stat").read_text().split("\n")[0].split()[1:9]]
    return sum(fields), fields[3] + fields[4]  # total, idle and waiting for disk


def _windows_times() -> tuple[int, int]:
    import ctypes
    from ctypes import wintypes

    idle, kernel, user = wintypes.FILETIME(), wintypes.FILETIME(), wintypes.FILETIME()
    refs = (ctypes.byref(idle), ctypes.byref(kernel), ctypes.byref(user))
    if not ctypes.windll.kernel32.GetSystemTimes(*refs):
        raise OSError("GetSystemTimes failed")
    idle_time, kernel_time, user_time = (
        (part.dwHighDateTime << 32) | part.dwLowDateTime for part in (idle, kernel, user)
    )
    return kernel_time + user_time, idle_time  # kernel time includes idle time


def _linux_memory() -> tuple[int, int]:
    values = {}
    for line in Path("/proc/meminfo").read_text().splitlines():
        name, rest = line.split(":", 1)
        values[name] = int(rest.split()[0]) * 1024
    return values["MemTotal"], values["MemAvailable"]


def _windows_memory() -> tuple[int, int]:
    import ctypes
    from ctypes import wintypes

    class Status(ctypes.Structure):
        _fields_ = [("length", wintypes.DWORD), ("load", wintypes.DWORD)] + [
            (name, ctypes.c_ulonglong)
            for name in ("total", "available", "a", "b", "c", "d", "e")
        ]

    status = Status()
    status.length = ctypes.sizeof(Status)
    if not ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status)):
        raise OSError("GlobalMemoryStatusEx failed")
    return status.total, status.available


class Meter:
    """Processor use is measured between one reading and the next."""

    def __init__(self) -> None:
        self._last: tuple[int, int] | None = None

    def read(self, folder: Path) -> dict[str, float | int | None]:
        """Percentages and bytes; None for anything this system cannot tell."""
        windows = sys.platform == "win32"
        cpu = memory_total = memory_used = disk_free = None
        try:
            total, idle = _windows_times() if windows else _linux_times()
            if self._last and total > self._last[0]:
                busy = 1 - (idle - self._last[1]) / (total - self._last[0])
                cpu = round(min(1.0, max(0.0, busy)) * 100)
            self._last = (total, idle)
        except (OSError, ValueError, IndexError):
            pass
        try:
            memory_total, available = _windows_memory() if windows else _linux_memory()
            memory_used = memory_total - available
        except (OSError, ValueError, KeyError, IndexError):
            pass
        try:
            while not folder.exists() and folder != folder.parent:
                folder = folder.parent
            disk_free = shutil.disk_usage(os.fspath(folder)).free
        except OSError:
            pass
        return {
            "cpu": cpu,
            "memory_used": memory_used,
            "memory_total": memory_total,
            "disk_free": disk_free,
        }


def battery() -> int | None:
    """Charge in percent; None on a computer without a battery."""
    if sys.platform == "win32":
        import ctypes

        class Power(ctypes.Structure):
            _fields_ = [(name, ctypes.c_byte) for name in ("ac", "flag", "percent", "saver")]
            _fields_ += [("life", ctypes.c_ulong), ("full", ctypes.c_ulong)]

        power = Power()
        if ctypes.windll.kernel32.GetSystemPowerStatus(ctypes.byref(power)):
            return power.percent if 0 <= power.percent <= 100 else None
        return None
    for found in Path("/sys/class/power_supply").glob("BAT*/capacity"):
        try:
            return int(found.read_text())
        except (OSError, ValueError):
            continue
    return None


def free_disk_gb(folder: Path) -> float:
    while not folder.exists():
        folder = folder.parent
    return shutil.disk_usage(folder).free / 1e9
