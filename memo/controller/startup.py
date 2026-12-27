"""The stages of starting up and how far along they are, shown by both windows."""

import time

# id -> (title, share of the whole start)
STAGES = {
    "check": ("Checking files", 2),
    "download": ("Downloading models", 60),
    "engine": ("Starting the AI engine", 4),
    "speech": ("Loading speech recognition", 12),
    "model": ("Loading the language model", 30),
    "tools": ("Preparing tools", 3),
    "microphone": ("Opening the microphone", 3),
}


class Startup:
    def __init__(self) -> None:
        self.reset()

    def reset(self) -> None:
        self._plan: list[str] = []
        self._at = 0
        self._began = self._entered = 0.0
        self._expected = 1.0
        self._counter = None
        self._shown = 0.0
        self._failed = False
        self._finished = False
        self.detail = ""

    def begin(self, stages: list[str]) -> None:
        self.reset()
        self._plan = [stage for stage in STAGES if stage in stages]
        self._began = self._entered = time.monotonic()

    def enter(self, stage: str, detail: str = "", expected: float = 2.0, counter=None) -> None:
        """expected: seconds it usually takes. counter: returns (bytes done, bytes to do)."""
        if stage not in self._plan:
            return
        self._at, self.detail = self._plan.index(stage), detail
        self._entered, self._expected = time.monotonic(), max(expected, 0.5)
        self._counter = counter

    def finish(self) -> None:
        self._finished = True

    def fail(self) -> None:
        self._failed = True

    def _fraction(self) -> float:
        """How far the current stage is. Without a byte count it follows the usual time."""
        if self._counter:
            done, total = self._counter()
            return min(1.0, done / total) if total else 0.0
        ratio = (time.monotonic() - self._entered) / self._expected
        # Nearly full at the usual time, then only creeping: never 100 before it is done.
        return 0.9 * ratio if ratio < 1 else 0.99 - 0.09 / ratio

    def view(self) -> dict | None:
        if not self._plan:
            return None
        weights = [STAGES[stage][1] for stage in self._plan]
        part = 0.0 if self._failed else self._fraction()
        if self._finished:
            percent = 100.0
        else:
            percent = 100 * (sum(weights[: self._at]) + weights[self._at] * part) / sum(weights)
        self._shown = max(self._shown, percent)
        steps = []
        for index, stage in enumerate(self._plan):
            if self._finished or index < self._at:
                state = "done"
            elif index == self._at:
                state = "failed" if self._failed else "active"
            else:
                state = "waiting"
            steps.append({"id": stage, "title": STAGES[stage][0], "state": state})
        return {
            "steps": steps,
            "title": STAGES[self._plan[self._at]][0],
            "detail": self.detail,
            "percent": int(self._shown),
            "step": self._at + 1,
            "count": len(self._plan),
            "elapsed": int(time.monotonic() - self._began),
            # Only a byte count is measured; the rest follows the time it usually takes.
            "estimated": self._counter is None,
        }
