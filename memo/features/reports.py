"""Charts of MeMo's activity and the computer's load, exported as HTML, PNG or PDF."""

import csv
import html
import re
from collections import Counter
from datetime import date, timedelta
from pathlib import Path

from memo.features.base import (
    Feature,
    FeatureError,
    button,
    buttons,
    chart,
    field,
    form,
)
from memo.tools.base import Args, Risk, Tool, obj

KINDS = ["bar", "line", "pie"]
LABELLED = r"\s*[-*•]?\s*(.{1,40}?)\s*[:=|\t]\s*(-?\d[\d,]*(?:\.\d+)?)"
COLORS = ["#7c6cff", "#22d3ee", "#34d399", "#fb7185", "#fbbf24", "#a78bfa", "#60a5fa"]


def draw(title: str, points: list, kind: str = "bar"):
    """A chart as a Pillow picture; labels stay Latin or numbers where fonts are basic."""
    from PIL import Image, ImageDraw, ImageFont

    font = ImageFont.load_default(16)
    picture = Image.new("RGB", (900, 500), "white")
    pen = ImageDraw.Draw(picture)
    pen.text((30, 20), title, "black", font)
    values = [max(0, float(v)) for _, v in points] or [0]
    top = max(values) or 1
    if kind == "pie":
        total, start = sum(values) or 1, -90.0
        for number, ((label, _), value) in enumerate(zip(points, values, strict=False)):
            color = COLORS[number % len(COLORS)]
            end = start + 360 * value / total
            pen.pieslice((60, 70, 440, 450), start, end, color)
            start = end
            pen.rectangle((500, 90 + number * 28, 516, 106 + number * 28), color)
            pen.text((525, 90 + number * 28), f"{label}: {value:g}", "black", font)
        return picture
    step = 840 / max(1, len(points))
    spots = []
    for number, ((label, _), value) in enumerate(zip(points, values, strict=False)):
        x, y = 30 + number * step, 440 - 370 * value / top
        spots.append((x + step / 2, y))
        if kind == "bar":
            pen.rectangle((x + step * 0.15, y, x + step * 0.85, 440), COLORS[0])
        pen.text((x + 4, 450), str(label)[: max(1, int(step / 9))], "black", font)
        pen.text((x + 4, y - 22), f"{value:g}", "black", font)
    if kind == "line" and len(spots) > 1:
        pen.line(spots, COLORS[0], 3)
    pen.line((30, 440, 870, 440), "gray")
    return picture


def export(charts: list[tuple[str, list, str]], folder: Path, kind: str) -> Path:
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"report-{date.today():%Y%m%d}.{kind}"
    if kind == "html":
        parts = ['<!doctype html><meta charset="utf-8"><title>MeMo report</title>'
                 "<style>body{font-family:sans-serif;max-width:60em;margin:auto}"
                 "div.b{background:#7c6cff;height:1em}td{padding:2px 8px}</style>"]
        for title, points, _ in charts:
            top = max([float(v) for _, v in points] or [1]) or 1
            rows = "".join(
                f'<tr><td dir="auto">{html.escape(str(label))}</td><td>{value}</td>'
                f'<td style="width:30em"><div class="b" style="width:{100 * value / top:.0f}%">'
                "</div></td></tr>" for label, value in points)
            parts.append(f'<h2 dir="auto">{html.escape(title)}</h2><table>{rows}</table>')
        path.write_text("".join(parts), "utf-8")
    elif kind in ("png", "pdf"):
        from PIL import Image

        pictures = [draw(*one) for one in charts]
        if kind == "pdf":
            pictures[0].save(path, save_all=True, append_images=pictures[1:])
        else:
            sheet = Image.new("RGB", (900, 500 * len(pictures)), "white")
            for number, picture in enumerate(pictures):
                sheet.paste(picture, (0, 500 * number))
            sheet.save(path)
    else:
        raise FeatureError("Choose HTML, PNG or PDF.")
    return path


class Reports(Feature):
    id = "reports"
    title = "Visual reports"
    summary = "Charts of your activity, resources and your own data"
    group = "Knowledge"

    def __init__(self, hub) -> None:
        super().__init__(hub)
        self.own: tuple[str, list, str] | None = None

    def charts(self) -> list[tuple[str, list, str]]:
        history = self.hub.controller.command_history()
        days = [(date.today() - timedelta(n)).isoformat() for n in range(6, -1, -1)]
        per_day = Counter(one["time"][:10] for one in history)
        often = Counter(one["text"][:20] for one in history).most_common(6)
        tasks = self.hub.controller.tasks()
        samples = list(self.hub.features["performance"].samples)
        found = [
            ("Memory before and now (%)",
             [["Before", samples[0][2]], ["Now", samples[-1][2]]] if samples else [], "bar"),
            ("Commands per day", [[d[5:], per_day[d]] for d in days], "bar"),
            ("Most used commands", [list(one) for one in often], "pie"),
            ("Tasks", [["Done", sum(t["done"] for t in tasks)],
                       ["Open", sum(not t["done"] for t in tasks)]], "pie"),
            ("Memory use (%)", [[t, m] for t, _, m in
                                list(self.hub.features["performance"].samples)[-15:]], "line"),
        ]
        return [self.own, *found] if self.own else found

    def from_csv(self, path: Path, kind: str) -> None:
        """First column as labels, the first numeric column as values."""
        with path.open(newline="", encoding="utf-8-sig", errors="replace") as file:
            rows = list(csv.reader(file))[:1000]
        for column in range(1, len(rows[0]) if rows else 0):
            points = []
            for row in rows[1:41]:
                try:
                    points.append([row[0][:20], float(row[column].replace(",", ""))])
                except (ValueError, IndexError):
                    continue
            if points:
                self.own = (f"{path.name}: {rows[0][column]}", points, kind)
                return
        raise FeatureError("No numbers were found in that file.")

    def from_text(self, report: str, kind: str) -> None:
        """Lines like "name: 12" in any report become a chart."""
        points = []
        for line in report.splitlines():
            if found := re.match(LABELLED, line):
                points.append([found[1], float(found[2].replace(",", ""))])
        if not points:
            raise FeatureError("No numbers were found in that file.")
        self.own = ("Your data", points[:40], kind)

    def shown(self) -> list[tuple[str, list, str]]:
        hidden = self.store({"hidden": []}).load()["hidden"]
        return [one for one in self.charts() if one[0] not in hidden]

    def tools(self) -> list[Tool]:
        async def make_report(args: Args) -> str:
            path = export(self.shown(), self.hub.data_dir / "data" / "reports",
                          args.get("format", "html"))
            return f"Saved the report to {path}."

        return [Tool("make_report", "Make a chart report of MeMo's activity and tasks.",
                     obj(format={"type": "string", "enum": ["html", "png", "pdf"]}), Risk.LOW,
                     make_report)]

    def page(self):
        blocks = [form("data", "Show", field("path", "Chart a CSV file", "file"),
                       field("kind", "Chart type", "select", "bar", KINDS)),
                  buttons(button("Export HTML", "export", format="html"),
                          button("Export PNG", "export", format="png"),
                          button("Export PDF", "export", format="pdf"))]
        hidden = self.store({"hidden": []}).load()["hidden"]
        blocks.append(form("paste", "Show", field("report", "Or paste a report", "textarea"),
                           field("kind", "Chart type", "select", "bar", KINDS)))
        blocks.append(form("choose", "Save", *[
            field(f"chart{n}", title, "check", title not in hidden)
            for n, (title, _, _) in enumerate(self.charts()) if title != "Your data"
            and ":" not in title]))
        blocks += [chart(title, points, "bar" if kind == "pie" else kind)
                   for title, points, kind in self.shown() if points]
        return blocks

    def act_data(self, args):
        from memo.tools import files

        kind = args.get("kind") if args.get("kind") in KINDS else "bar"
        self.from_csv(files.resolve(str(args.get("path", ""))), kind)

    def act_paste(self, args):
        kind = args.get("kind") if args.get("kind") in KINDS else "bar"
        self.from_text(str(args.get("report", "")), kind)

    def act_choose(self, args):
        hidden = [title for n, (title, _, _) in enumerate(self.charts())
                  if args.get(f"chart{n}") is False]
        self.store({"hidden": []}).save({"hidden": hidden})

    def act_export(self, args):
        path = export(self.shown(), self.hub.data_dir / "data" / "reports", str(args["format"]))
        return {"output": str(path), "message": "Saved."}
