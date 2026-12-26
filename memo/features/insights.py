"""Activity insights: what MeMo was used for, worked out on this computer only."""

from collections import Counter
from datetime import date, datetime, timedelta

from memo.features.base import (
    Feature,
    button,
    buttons,
    chart,
    heading,
    item,
    items,
    note,
)
from memo.features.knowledge import normalize
from memo.settings.permissions import title_of
from memo.tools.base import Args, Risk, Tool, obj


def days(count: int, today: date | None = None) -> list[str]:
    today = today or date.today()
    return [(today - timedelta(n)).isoformat() for n in range(count - 1, -1, -1)]


def figures(commands: list, actions: list, missions: list, span: list[str]) -> list:
    """[(label, value)] for the days of the span."""
    wanted = set(span)
    asked = [c for c in commands if c["time"][:10] in wanted]
    done = [a for a in actions if a.get("time", "")[:10] in wanted
            and a.get("outcome") in ("ok", "failed", "denied")]
    timed = [m["seconds"] for m in missions if m["started"][:10] in wanted]
    found = [("Commands", len(asked)), ("Actions", len(done)),
             ("Failed", sum(a["outcome"] == "failed" for a in done)),
             ("Refused", sum(a["outcome"] == "denied" for a in done))]
    if timed:
        found += [("Average time per command (s)", round(sum(timed) / len(timed), 1)),
                  ("Longest command (s)", round(max(timed), 1))]
    return found


class Insights(Feature):
    id = "insights"
    title = "Activity insights"
    summary = "How you use MeMo, day by day, kept on this computer"
    group = "Knowledge"

    def data(self):
        return self.store({"recording": True})

    def recording(self) -> bool:
        return bool(self.data().load().get("recording", True))

    def gathered(self) -> tuple[list, list, list]:
        controller = self.hub.controller
        return (controller.command_history(), controller.history(2000),
                self.hub.features["mission"].missions())

    def figures(self, count: int) -> list:
        return figures(*self.gathered(), days(count))

    def report(self, count: int) -> str:
        span = days(count)
        used = Counter(a["tool"].replace("_", " ") for a in self.gathered()[1]
                       if a.get("time", "")[:10] in span and a.get("outcome") == "ok")
        return "\n".join([f"{span[0]} → {span[-1]}",
                          *(f"{label}: {value}" for label, value in self.figures(count)),
                          *(f"• {name}: {n}" for name, n in used.most_common(5))])

    def _figures(self, count: int):
        return items([item(str(value), "", badge=label)
                      for label, value in self.figures(count)], "")

    def tools(self) -> list[Tool]:
        async def activity_report(args: Args) -> str:
            return self.report(7 if args.get("period") == "week" else 1)

        return [Tool("activity_report", "How MeMo was used today or in the last week.",
                     obj(period={"type": "string", "enum": ["day", "week"]}), Risk.LOW,
                     activity_report)]

    def page(self):
        on = self.recording()
        commands, actions, missions = self.gathered()
        span = days(14)
        per_day = Counter(c["time"][:10] for c in commands)
        finished = Counter(m["started"][:10] for m in missions if m["status"] == "Done")
        ran = [a for a in actions if a.get("outcome") == "ok"]
        groups = Counter(title_of(a["tool"]) or "Other" for a in ran)
        often = Counter(normalize(c["text"])[:30] for c in commands).most_common(6)
        times = Counter(f"{datetime.fromisoformat(c['time']).hour:02d}" for c in commands)
        blocks = [
            note("Everything here stays on this computer. The security log of actions is "
                 "always kept and can be cleared in History."),
            buttons(button("Stop recording activity", "record", on=False) if on
                    else button("Record activity", "record", on=True),
                    button("Delete the recorded activity", "clear", "Delete this?")),
            heading("Today"), self._figures(1),
            heading("This week"), self._figures(7),
            chart("Commands per day", [[d[5:], per_day[d]] for d in span]),
            chart("Finished tasks per day", [[d[5:], finished[d]] for d in span], "line"),
            chart("Commands by hour", [[h, times[h]] for h in sorted(times)]),
            heading("By category"),
            items([item(str(n), "", badge=name) for name, n in groups.most_common()],
                  "Nothing to show."),
            heading("Repeated most"),
            items([item(words, str(n)) for words, n in often if n > 1], "Nothing to show."),
        ]
        if missions:
            slow = sorted(missions, key=lambda m: -m["seconds"])[:5]
            blocks += [heading("Slowest commands"), items(
                [item(m["command"], f"{m['seconds']}s") for m in slow], "")]
        return blocks

    def act_record(self, args):
        self.data().save({"recording": bool(args.get("on"))})

    def act_clear(self, _):
        self.hub.controller._commands().clear()
        missions = self.hub.features["mission"]._data()
        data = missions.load()
        data["missions"] = []
        missions.save(data)
        return "Saved."
