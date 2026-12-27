"""How busy the computer is right now: processor, memory and NVIDIA graphics card.

A background thread measures while someone is asking, so asking never waits.
"""

import ctypes
import logging
import shutil
import subprocess
import sys
import threading
import time
from pathlib import Path

log = logging.getLogger(__name__)

EVERY = 2.0  # seconds between measurements
IDLE_AFTER = 6.0  # stop when nobody has asked for this long

_latest: dict = {}
_asked = 0.0
_thread: threading.Thread | None = None
_lock = threading.Lock()


def read() -> dict:
    """The latest measurement; empty until the first one is made."""
    global _asked, _thread
    _asked = time.monotonic()
    with _lock:
        if not (_thread and _thread.is_alive()):
            _thread = threading.Thread(target=_watch, daemon=True)
            _thread.start()
    return dict(_latest)


def _watch() -> None:
    nvidia = shutil.which("nvidia-smi")
    before = None
    try:
        before = _cpu_times()
        time.sleep(0.5)
        while time.monotonic() - _asked < IDLE_AFTER:
            now = _cpu_times()
            busy, total = now[0] - before[0], now[1] - before[1]
            before = now
            used, size = _memory()
            found = {
                "cpu": round(100 * max(0, min(1, busy / total))) if total else 0,
                "ram": round(used / 1e9, 1),
                "ram_total": round(size / 1e9),
            }
            if nvidia:
                card = _graphics(nvidia)
                if card:
                    found.update(card)
                else:
                    nvidia = None  # it does not answer; do not keep starting it
            _latest.clear()
            _latest.update(found)
            time.sleep(EVERY)
    except (OSError, ValueError, KeyError, IndexError):
        log.warning("Could not measure resource usage", exc_info=True)


def _cpu_times() -> tuple[int, int]:
    """(busy, total) processor time since the computer started."""
    if sys.platform == "win32":
        idle, kernel, user = (ctypes.c_ulonglong() for _ in range(3))
        if not ctypes.windll.kernel32.GetSystemTimes(
            ctypes.byref(idle), ctypes.byref(kernel), ctypes.byref(user)
        ):
            raise OSError("GetSystemTimes failed")
        total = kernel.value + user.value  # kernel time includes the idle time
        return total - idle.value, total
    ticks = [int(n) for n in Path("/proc/stat").read_text().splitlines()[0].split()[1:9]]
    return sum(ticks) - ticks[3] - ticks[4], sum(ticks)


class _MemoryStatus(ctypes.Structure):
    _fields_ = [("length", ctypes.c_ulong), ("load", ctypes.c_ulong)] + [
        (name, ctypes.c_ulonglong)
        for name in ("total", "available", "page_total", "page_available", "virtual_total",
                     "virtual_available", "extended")
    ]


def _memory() -> tuple[int, int]:
    """(used, total) memory in bytes."""
    if sys.platform == "win32":
        status = _MemoryStatus(length=ctypes.sizeof(_MemoryStatus))
        if not ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status)):
            raise OSError("GlobalMemoryStatusEx failed")
        return status.total - status.available, status.total
    lines = Path("/proc/meminfo").read_text().splitlines()
    sizes = {name: int(rest.split()[0]) * 1024 for name, rest in (x.split(":", 1) for x in lines)}
    return sizes["MemTotal"] - sizes["MemAvailable"], sizes["MemTotal"]


def _graphics(program: str) -> dict:
    try:
        done = subprocess.run(
            [program, "--query-gpu=utilization.gpu,memory.used,memory.total",
             "--format=csv,noheader,nounits"],
            capture_output=True, text=True, timeout=5,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        load, used, total = (float(n) for n in done.stdout.splitlines()[0].split(","))
    except (OSError, subprocess.SubprocessError, ValueError, IndexError):
        return {}
    return {"gpu": round(load), "vram": round(used / 1024, 1), "vram_total": round(total / 1024)}
