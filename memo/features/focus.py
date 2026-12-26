"""Focus mode: a timer for one task, with distractions held back until it ends."""

import time

from memo.features.base import (
    Feature,
    FeatureError,
    button,
    buttons,
    chart,
    field,
    form,
    heading,
    item,
    items,
    note,
)


def clock(seconds: float) -> str:
    return f"{int(seconds) // 60:02}:{int(seconds) % 60:02}"


class Focus(Feature):
    id = "focus"
    title = "Focus mode"
    summary = "A timer for one task, without distractions"
    group = "Productivity"
    live = True

    def __init__(self, hub) -> None:
        super().__init__(hub)
        self.session: dict | None = None

    def data(self):
        return self.store({"done": [], "start": "", "end": "", "quiet": True}, "focus")

    def state(self) -> dict | None:
        if not self.session:
            return None
        left = max(0.0, self.session["ends"] - time.time())
        return {"task": self.session["task"], "left": int(left), "total": self.session["total"]}

    def start(self, task: str, minutes: int) -> None:
        if not 1 <= minutes <= 480:
            raise FeatureError("Choose between 1 and 480 minutes.")
        saved = self.data().load()
        self.session = {"task": task, "total": minutes * 60, "ends": time.time() + minutes * 60,
                        "quiet": saved["quiet"], "shown": 0.0}
        self._run(saved["start"])
        self._announce()

    def _run(self, commands: str) -> None:
        for line in commands.splitlines():
            if line.strip():
                self.hub.command(line.strip())

    def _announce(self) -> None:
        state = self.state()
        self.hub.emit("focus", state=state, quiet=bool(self.session and self.session["quiet"]))

    def finish(self, completed: bool) -> None:
        if not self.session:
            return
        session, self.session = self.session, None
        saved = self.data().load()
        spent = session["total"] - max(0.0, session["ends"] - time.time())
        day = time.strftime("%Y-%m-%d")
        saved["done"] = [[day, session["task"], int(spent // 60)], *saved["done"]][:200]
        self.data().save(saved)
        # Everything goes back: nothing was changed but what is held in self.session.
        self._announce()
        self._run(saved["end"])
        if completed:
            self.hub.emit("reminder", text=f"Focus time is over: {session['task']}")

    def quiet(self) -> bool:
        return bool(self.session and self.session["quiet"])

    def tick(self) -> None:
        if not self.session:
            return
        if time.time() >= self.session["ends"]:
            self.finish(True)
        elif time.time() - self.session["shown"] >= 5:
            self.session["shown"] = time.time()
            self._announce()

    def page(self):
        saved = self.data().load()
        state = self.state()
        blocks = []
        if state:
            done = state["total"] - state["left"]
            blocks += [
                items([item(state["task"], clock(state["left"]), badge="Working")], ""),
                chart("Minutes: done and left", [["✓", done // 60], ["…", state["left"] // 60]]),
                buttons(button("Stop", "finish")),
            ]
        else:
            tasks = [one["title"] for one in self.hub.controller.tasks() if not one.get("done")]
            blocks += [
                form(
                    "begin", "Start",
                    field("task", "What will you work on?", value=tasks[0] if tasks else ""),
                    field("minutes", "Minutes", "number", 25),
                ),
                note("While it runs: no wake sound, no automatic rules, a calmer window."),
                form(
                    "setup", "Save",
                    field("quiet", "Hold distractions back", "check", saved["quiet"]),
                    field("start", "Commands when it starts, one per line", "textarea",
                          saved["start"]),
                    field("end", "Commands when it ends, one per line", "textarea", saved["end"]),
                ),
            ]
        days: dict[str, int] = {}
        for day, _, minutes in saved["done"]:
            days[day] = days.get(day, 0) + minutes
        blocks += [
            heading("Progress"),
            chart("Focus minutes per day", [[d[5:], m] for d, m in sorted(days.items())][-14:]),
        ]
        return blocks

    def act_begin(self, args):
        task = str(args.get("task", "")).strip()[:200] or "Focus"
        self.start(task, int(float(args.get("minutes", 25))))

    def act_finish(self, args):
        self.finish(False)

    def act_setup(self, args):
        saved = self.data().load()
        saved.update(quiet=args.get("quiet") is True, start=str(args.get("start", ""))[:2000],
                     end=str(args.get("end", ""))[:2000])
        self.data().save(saved)
        return "Saved."
