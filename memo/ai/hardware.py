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


def _windows_gpu() -> tuple[str, float]:
    """An AMD or Intel card with its own memory, from the display drivers' registry keys."""
    import winreg

    base = r"SYSTEM\CurrentControlSet\Control\Class\{4d36e968-e325-11ce-bfc1-08002be10318}"
    best = ("", 0.0)
    for number in range(16):
        try:
            with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, f"{base}\\{number:04}") as key:
                name = winreg.QueryValueEx(key, "DriverDesc")[0]
                size = winreg.QueryValueEx(key, "HardwareInformation.qwMemorySize")[0]
        except OSError:
            continue
        memory = int(size) / GIB
        # Integrated graphics report little memory and are no faster than the processor.
        if memory >= 3.5 and memory > best[1]:
            best = (str(name), memory)
    return best


@cache
def detect() -> Hardware:
    ram = _ram_bytes() / GIB
    gpu, vram = _nvidia()
    if not gpu and sys.platform == "win32":
        gpu, vram = _windows_gpu()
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


@dataclass(frozen=True)
class Choice:
    llm: str
    speech: str
    reason: str  # why, in words the user can read


def recommend(hardware: Hardware, language: str = "Persian", disk_gb: float = 1000) -> Choice:
    """The most accurate models that still answer quickly on this computer."""
    apple = hardware.gpu == "Apple Silicon"
    if language == "Persian":
        speech = "persian-turbo" if fits(hardware, 6) else "whisper-small"
    else:
        speech = "whisper-medium" if fits(hardware, 8) and hardware.cores >= 8 else "whisper-small"

    big_card = hardware.vram_gb >= (15 if apple else 7.5)
    if fits(hardware, 16) and big_card and disk_gb >= 9:
        llm, why = "holo-3.1-9b", "a large graphics memory runs the most accurate model quickly"
    elif fits(hardware, 8) and (hardware.vram_gb >= 3.5 or hardware.cores >= 8) and disk_gb >= 5:
        processor = "graphics card" if hardware.gpu else "processor"
        llm, why = "holo-3.1-4b", f"your {processor} can run the balanced model quickly"
    elif fits(hardware, 6) and disk_gb >= 5:
        llm, why = "holo-3.1-4b", "it is the lightest accurate model made for this work"
    else:
        llm, why = "holo-3.1-0.8b", "memory or disk space is limited, so the smallest model fits"
    facts = f"{hardware.ram_gb:g} GB memory, {hardware.cores} cores"
    if hardware.gpu:
        facts += f", {hardware.gpu}"
    return Choice(llm, speech, f"With {facts}: {why}.")
