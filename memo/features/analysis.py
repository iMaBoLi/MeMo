"""Data analysis studio: look into CSV, Excel and JSON files on this computer."""

import json
from pathlib import Path

from memo.features import tables
from memo.features.base import (
    Feature,
    FeatureError,
    button,
    buttons,
    chart,
    field,
    form,
    note,
    table,
    text,
)
from memo.features.common import json_in, source, target
from memo.features.reports import export
from memo.features.textactions import DATA_RULE
from memo.tools.base import Args, Risk, Tool, obj

SHOWN = 100
PLAN_PROMPT = (
    'Turn the question about a table into one JSON object: {"where": [[column, op, value]], '
    '"group": column, "agg": [fn, column], "sort": [column, "desc"], "limit": n}. op is one of '
    f"{', '.join(tables.OPS)}; fn is one of {', '.join(tables.AGGS)}. Leave out what is not "
    "needed. Answer with the JSON only. " + DATA_RULE)


def as_text(header, rows) -> str:
    return "\n".join(" | ".join(str(c) for c in row) for row in [header, *rows])


class Analysis(Feature):
    id = "analysis"
    title = "Data analysis"
    summary = "Question, check and chart CSV, Excel and JSON data"
    group = "Studios"

    def __init__(self, hub) -> None:
        super().__init__(hub)
        self.path: Path | None = None
        self.header: list[str] = []
        self.rows: list[list] = []
        self.view: tuple[list[str], list[list]] = ([], [])
        self.points: list = []
        self.kind = "bar"

    def open(self, path: Path) -> None:
        self.header, self.rows = tables.load(path)
        self.path, self.view, self.points = path, (self.header, self.rows), []

    def ask(self, question: str) -> dict:
        sample = as_text(self.header, self.rows[:5])
        reply = self.hub.ask(PLAN_PROMPT, f"{sample}\n\nQuestion: {question[:1000]}")
        plan = json_in(reply, dict)
        if plan is None:
            raise FeatureError("The model did not give a usable plan. Try other words.")
        return plan

    def tools(self) -> list[Tool]:
        async def analyze_data(args: Args) -> str:
            header, rows = tables.load(source(args["path"], tables.KINDS))
            if not (args.get("plan") or "").strip():
                summary = as_text(tables.PROFILE_HEADER, tables.profile(header, rows))
                extra = "\n".join(tables.patterns(header, rows))
                return (f"{len(rows)} rows, {len(tables.duplicates(rows))} duplicates.\n"
                        f"{summary}\n{extra}")[:4000]
            try:
                plan = json.loads(args["plan"])
                header, rows = tables.query(header, rows, plan)
            except (ValueError, TypeError) as error:
                raise FeatureError("The plan is not valid JSON.") from error
            return as_text(header, rows[:60])[:4000]

        return [Tool(
            "analyze_data",
            "Look into a CSV, Excel or JSON file. Without a plan: columns, statistics, "
            'duplicates. With a plan (JSON text) {"where": [[col, op, value]], "group": col, '
            '"agg": ["sum", col], "sort": [col, "desc"], "limit": n}: the answer.',
            obj(["path"], path={"type": "string"}, plan={"type": "string"}), Risk.LOW,
            analyze_data)]

    def page(self):
        blocks = [form("load", "Open", field("path", "CSV, Excel or JSON file", "file"))]
        if not self.path:
            return blocks + [note("Open a file to begin. It stays on this computer.")]
        header, rows = self.view
        names = ["", *self.header]
        blocks += [
            form("filter", "Apply",
                 field("column", "Column", "select", "", names),
                 field("op", "Comparison", "select", "contains", list(tables.OPS)),
                 field("value", "Value", "text"),
                 field("sort", "Sort by", "select", "", names),
                 field("desc", "Largest first", "check", False)),
            form("group", "Calculate",
                 field("group", "Group by", "select", "", names),
                 field("agg", "Calculation", "select", "count", list(tables.AGGS)),
                 field("column", "Of column", "select", "", names)),
            form("question", "Ask", field("question", "Ask in your own words", "text")),
            buttons(button("Statistics", "statistics"), button("Duplicates", "duplicates"),
                    button("Missing values", "missing"), button("Patterns", "patterns"),
                    button("Show all rows", "reset")),
            table(header, rows[:SHOWN]),
            text(f"{len(rows)} / {len(self.rows)}"),
            form("plot", "Draw chart", field("label", "Labels", "select", header[0], header),
                 field("value", "Values", "select", header[-1], header),
                 field("kind", "Chart type", "select", self.kind, ["bar", "line", "pie"])),
        ]
        if self.points:
            blocks.append(chart(self.path.name, self.points,
                                "bar" if self.kind == "pie" else self.kind))
            blocks.append(buttons(button("Export chart PNG", "chart_export", format="png"),
                                  button("Export chart HTML", "chart_export", format="html")))
        blocks.append(form("save", "Export data",
                           field("path", "File name", "text", f"{self.path.stem}-result.xlsx")))
        return blocks

    def _need(self) -> None:
        if not self.path:
            raise FeatureError("Choose a file first.")

    def act_load(self, args):
        self.open(source(args.get("path"), tables.KINDS))
        return f"{len(self.rows)} rows."

    def act_reset(self, _):
        self.view = (self.header, self.rows)

    def act_filter(self, args):
        self._need()
        plan: dict = {}
        if args.get("column"):
            plan["where"] = [[args["column"], args.get("op", "contains"), args.get("value", "")]]
        if args.get("sort"):
            plan["sort"] = [args["sort"], "desc" if args.get("desc") else "asc"]
        self.view = tables.query(self.header, self.rows, plan)

    def act_group(self, args):
        self._need()
        kind = args.get("agg", "count")
        if kind != "count" and not args.get("column"):
            raise FeatureError("Choose the column to calculate.")
        self.view = tables.query(self.header, self.rows, {
            "group": args.get("group"), "agg": [kind, args.get("column", "")]})

    def act_question(self, args):
        self._need()
        question = str(args.get("question", "")).strip()
        if not question:
            raise FeatureError("Write a question first.")
        plan = self.ask(question)
        self.view = tables.query(self.header, self.rows, plan)
        return {"output": json.dumps(plan, ensure_ascii=False)}

    def act_statistics(self, _):
        self._need()
        self.view = (tables.PROFILE_HEADER, tables.profile(self.header, self.rows))

    def act_duplicates(self, _):
        self._need()
        found = tables.duplicates(self.rows)
        self.view = (self.header, [self.rows[n] for n in found])
        return f"{len(found)} duplicate rows."

    def act_missing(self, _):
        self._need()
        self.view = (self.header,
                     [r for r in self.rows if any(str(c).strip() == "" for c in r)])
        return f"{len(self.view[1])} rows with missing values."

    def act_patterns(self, _):
        self._need()
        found = tables.patterns(self.header, self.rows)
        return {"output": "\n".join(found) or "No clear patterns."}

    def act_plot(self, args):
        self._need()
        header, rows = self.view
        label, value = (tables.column(header, args.get(k, "")) for k in ("label", "value"))
        self.points = [[str(r[label])[:24], v] for r in rows
                       if (v := tables.number(r[value])) is not None][:40]
        self.kind = args.get("kind") if args.get("kind") in ("bar", "line", "pie") else "bar"
        if not self.points:
            raise FeatureError("No numbers were found in that file.")

    def act_chart_export(self, args):
        if not self.points:
            raise FeatureError("Draw a chart first.")
        path = export([(self.path.name, self.points, self.kind)],
                      Path.home() / "MeMo reports", str(args.get("format")))
        return {"message": "Saved.", "output": str(path)}

    def act_save(self, args):
        self._need()
        path = target(args.get("path"), self.path.with_name(f"{self.path.stem}-result.xlsx"))
        tables.save(path, *self.view)
        return {"message": "Saved.", "output": str(path)}
