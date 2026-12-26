"""Look at this computer to suggest which local models suit it."""

import os
import platform
import shutil
import subprocess
import sys
from dataclasses import dataclass
from functools import cache
from pathlib import Path

GIB = 1024**3


@dataclass(frozen=True)
class Hardware:
    ram_gb: float
    cores: int
    gpu: str  # name of the graphics card the models can use, or ""
    vram_gb: float


def _ram_bytes() -> int:
    if sys.platform != "win32":
        return os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES")
    import ctypes

    class Status(ctypes.Structure):
        _fields_ = [("length", ctypes.c_ulong), ("load", ctypes.c_ulong)] + [
            (name, ctypes.c_ulonglong)
            for name in ("total", "free", "page", "page_free", "virtual", "virtual_free", "extra")
        ]

    status = Status()
    status.length = ctypes.sizeof(status)
    ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status))
    return status.total


def _nvidia() -> tuple[str, float]:
    program = shutil.which("nvidia-smi")
    if not program:
        return "", 0.0
    command = [program, "--query-gpu=name,memory.total", "--format=csv,noheader,nounits"]
    try:
        output = subprocess.run(
            command,
            capture_output=True,
            text=True,
            check=True,
            timeout=10,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        ).stdout
        name, megabytes = output.splitlines()[0].rsplit(",", 1)
        return name.strip(), int(megabytes) / 1024
    except (OSError, subprocess.SubprocessError, ValueError, IndexError):
        return "", 0.0


@cache
def detect() -> Hardware:
    ram = _ram_bytes() / GIB
    gpu, vram = _nvidia()
    if not gpu and sys.platform == "darwin" and platform.machine() == "arm64":
        gpu, vram = "Apple Silicon", ram  # memory is shared with the processor
    return Hardware(round(ram, 1), os.cpu_count() or 1, gpu, round(vram, 1))


def free_disk_gb(folder: Path) -> float:
    while not folder.exists():
        folder = folder.parent
    return round(shutil.disk_usage(folder).free / GIB, 1)


def fits(hardware: Hardware, ram_needed: int) -> bool:
    # A computer sold with 8 GB reports a little less.
    return hardware.ram_gb >= ram_needed - 0.6


def recommend(hardware: Hardware) -> tuple[str, str]:
    """The (command model, speech model) that suit this computer."""
    speech = "persian-turbo" if fits(hardware, 6) else "whisper-small"
    if fits(hardware, 16) and hardware.vram_gb >= 7.5:
        return "qwen3.5-9b", speech
    # Without a graphics card the 4B model needs a strong processor to feel quick.
    if fits(hardware, 8) and (hardware.gpu or hardware.cores >= 8):
        return "qwen3.5-4b", speech
    if fits(hardware, 6):
        return "qwen3.5-2b", speech
    return "qwen3.5-0.8b", speech
