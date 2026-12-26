"""Watch memory pressure and ease off: no effects, and a warning."""

import subprocess
import sys
import time
from collections import deque

from memo.features.base import Feature, button, buttons, chart, field, form, note
from memo.system import resources

HIGH_MEMORY, LOW_MEMORY = 90, 80


def gpu() -> tuple[int, int, int] | None:
    """(load %, memory used MB, memory total MB) of an NVIDIA card, else None."""
    try:
        done = subprocess.run(
            ["nvidia-smi", "--query-gpu=utilization.gpu,memory.used,memory.total",
             "--format=csv,noheader,nounits"], capture_output=True, text=True, timeout=5,
            creationflags=0x08000000 if sys.platform == "win32" else 0)
        load, used, total = (int(part) for part in done.stdout.splitlines()[0].split(","))
        return load, used, total
    except (OSError, ValueError, IndexError, subprocess.TimeoutExpired):
        return None


def lower_priority() -> None:
    """Let the user's own programs come first."""
    try:
        if sys.platform == "win32":
            import ctypes

            kernel = ctypes.windll.kernel32
            kernel.SetPriorityClass(kernel.GetCurrentProcess(), 0x4000)  # below normal
        else:
            import os

            os.nice(5 - os.nice(0) if os.nice(0) < 5 else 0)
    except OSError:
        pass


class Performance(Feature):
    id = "performance"
    title = "Performance"
    summary = "Memory, processor and graphics use, and what MeMo does about pressure"
    group = "System"
    live = True

    def __init__(self, hub) -> None:
        super().__init__(hub)
        self.meter = resources.Meter()
        self.samples: deque[tuple[str, int, int]] = deque(maxlen=60)
        self.pressure = False
        self.video: tuple[int, int, int] | None = None
        self._next = 0.0

    def settings(self):
        return self.store({"manage": True, "background": False})

    def sample(self, cpu: int | None, used: int | None, total: int | None) -> None:
        memory = round(used * 100 / total) if used and total else 0
        self.samples.append((time.strftime("%H:%M:%S"), cpu or 0, memory))
        video = 100 * self.video[1] / self.video[2] if self.video and self.video[2] else 0
        worst = max(memory, video)
        if not self.settings().load()["manage"]:
            worst = 0
        if worst >= HIGH_MEMORY and not self.pressure:
            self.pressure = True
            self.hub.emit("pressure", on=True)
            self.hub.emit("reminder", text="Memory is nearly full; visual effects are reduced.")
        elif worst < LOW_MEMORY and self.pressure:
            self.pressure = False
            self.hub.emit("pressure", on=False)

    def tick(self) -> None:
        if time.monotonic() < self._next:
            return
        self._next = time.monotonic() + 5
        if int(self._next) % 30 < 5:
            self.video = gpu()
        found = self.meter.read(self.hub.data_dir)
        self.sample(found["cpu"], found["memory_used"], found["memory_total"])
        if self.settings().load()["background"]:
            lower_priority()

    def page(self):
        saved = self.settings().load()
        blocks = [
            note("Under pressure effects are reduced; heavy work already runs in the "
                 "background."),
            chart("Processor (%)", [[t[-5:], c] for t, c, _ in list(self.samples)[-20:]]),
            chart("Memory (%)", [[t[-5:], m] for t, _, m in list(self.samples)[-20:]]),
        ]
        if self.video:
            blocks.append(chart("Graphics card (%)", [
                ["GPU", self.video[0]],
                ["VRAM", round(100 * self.video[1] / max(1, self.video[2]))]]))
        blocks += [
            form("save", "Save",
                 field("manage", "Reduce effects when memory is full", "check", saved["manage"]),
                 field("background", "Give other programs priority", "check",
                       saved["background"])),
            buttons(button("Unload the model when idle for 5 minutes", "idle")),
        ]
        return blocks

    def act_save(self, args):
        self.settings().save({"manage": bool(args.get("manage")),
                              "background": bool(args.get("background"))})
        return "Saved."

    def act_idle(self, args):
        self.hub.controller.set_preference("IDLE_UNLOAD", "5")
        return "Saved."
