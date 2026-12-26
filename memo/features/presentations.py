"""Presentation studio: slides from text, a file or a subject, as PPTX and PDF."""

import json
import re
from pathlib import Path

from memo.features import docmodel
from memo.features.base import (
    Feature,
    FeatureError,
    button,
    field,
    form,
    item,
    items,
    note,
)
from memo.features.common import source, target, unfenced
from memo.features.textactions import DATA_RULE
from memo.tools.base import Args, Risk, Tool, obj

# name: (background, title, text, accent)
THEMES = {
    "Midnight": ("10121F", "FFFFFF", "D7DAE8", "7C6CFF"),
    "Paper": ("FAFAF7", "14161C", "33363F", "2563EB"),
    "Forest": ("0F1F1A", "F0FFF7", "CDE8DC", "34D399"),
    "Sunset": ("2A1420", "FFF3EC", "F3D6CB", "FB7185"),
}
OUTLINE = (
    "Make the outline of a presentation in Markdown. Each slide starts with '## title', then "
    "3 to 5 short '- ' points, then a line 'Notes: ...' with what the speaker says. A table "
    "may be given in Markdown where numbers help. Use the language of the request. " + DATA_RULE)
PER_SLIDE = 6


def outline(content: str) -> list[dict]:
    """Slides [{title, points, notes, table}] from Markdown; long ones are split."""
    slides: list[dict] = []
    for line in content.splitlines():
        if found := re.match(r"\s*(?:notes|یادداشت)\s*:\s*(.+)", line, re.IGNORECASE):
            if slides:
                slides[-1]["notes"] += f"{found[1]} "
            continue
        for kind, value in docmodel.parse(line):
            if kind[0] == "h":
                slides.append({"title": value, "points": [], "notes": "", "table": []})
                continue
            if not slides:
                slides.append({"title": "", "points": [], "notes": "", "table": []})
            if kind == "table":
                slides[-1]["table"] += value
            else:
                slides[-1]["points"].append(value)
    if not any(s["points"] or s["table"] for s in slides[1:]) and len(slides) == 1:
        first = slides[0]
        slides = [first]
    found = []
    for slide in slides:
        points = slide["points"]
        for start in range(0, max(1, len(points)), PER_SLIDE):
            found.append({**slide, "points": points[start:start + PER_SLIDE],
                          "table": slide["table"] if not start else []})
    return found


def numbers(table: list[list[str]]):
    """(labels, values, name) when the table's second column is numeric."""
    try:
        rows = table[1:]
        values = [float(row[1].replace(",", "").rstrip("%٪")) for row in rows]
    except (ValueError, IndexError):
        return None
    return ([row[0] for row in rows], values, table[0][1]) if values else None


def write_pptx(slides: list[dict], path: Path, theme: str = "Midnight") -> None:
    from pptx import Presentation
    from pptx.chart.data import CategoryChartData
    from pptx.dml.color import RGBColor
    from pptx.enum.chart import XL_CHART_TYPE
    from pptx.enum.shapes import MSO_SHAPE
    from pptx.enum.text import PP_ALIGN
    from pptx.util import Emu, Inches, Pt

    back, head, body, accent = (RGBColor.from_string(c) for c in THEMES[theme])
    deck = Presentation()
    deck.slide_width, deck.slide_height = Inches(13.333), Inches(7.5)

    def write(frame, lines, size, color, bold=False):
        frame.word_wrap = True
        for number, line in enumerate(lines):
            paragraph = frame.paragraphs[0] if not number else frame.add_paragraph()
            paragraph.text = line
            paragraph.font.size, paragraph.font.bold = Pt(size), bold
            paragraph.font.color.rgb = color
            paragraph.space_after = Pt(10)
            if docmodel.rtl(line):
                paragraph.alignment = PP_ALIGN.RIGHT
                paragraph._p.get_or_add_pPr().set("rtl", "1")

    for number, data in enumerate(slides):
        # Layout 1 has a real title placeholder, so programs can read the outline.
        slide = deck.slides.add_slide(deck.slide_layouts[1])
        fill = slide.background.fill
        fill.solid()
        fill.fore_color.rgb = back
        cover = not number and not data["points"] and not data["table"]
        title, content = slide.placeholders[0], slide.placeholders[1]
        title.left, title.width = Inches(0.8), Inches(11.7)
        title.top, title.height = Inches(2.6 if cover else 0.5), Inches(1.6 if cover else 1.1)
        write(title.text_frame, [data["title"]], 48 if cover else 34, head, True)
        bar = slide.shapes.add_shape(
            MSO_SHAPE.RECTANGLE, Inches(0.9), Inches(4.4 if cover else 1.65), Inches(1.6),
            Emu(70000))
        bar.fill.solid()
        bar.fill.fore_color.rgb = accent
        bar.line.fill.background()
        beside = bool(data["table"] and data["points"])
        if data["points"]:
            content.left, content.top = Inches(0.8), Inches(2)
            content.width = Inches(5.6 if beside else 11.7)
            content.height = Inches(5)
            write(content.text_frame, data["points"], 22, body)
        else:
            content._element.getparent().remove(content._element)
        if table := data["table"]:
            left = Inches(6.8 if beside else 0.8)
            width = Inches(5.7 if beside else 11.7)
            if found := numbers(table):
                values = CategoryChartData()
                values.categories = found[0]
                values.add_series(found[2], found[1])
                chart = slide.shapes.add_chart(
                    XL_CHART_TYPE.COLUMN_CLUSTERED, left, Inches(2), width, Inches(4.8),
                    values).chart
                chart.has_legend = False
                chart.font.color.rgb = body
            else:
                wide = max(len(row) for row in table)
                grid = slide.shapes.add_table(
                    len(table), wide, left, Inches(2), width, Inches(0.5 * len(table))).table
                for y, row in enumerate(table):
                    for x, cell in enumerate(row):
                        grid.cell(y, x).text = cell
        if data["notes"].strip():
            slide.notes_slide.notes_text_frame.text = data["notes"].strip()
    deck.save(str(path))


def write_pdf(slides: list[dict], path: Path, theme: str = "Midnight") -> None:
    def rgb(value):
        return tuple(int(value[i:i + 2], 16) for i in (0, 2, 4))

    back, head, body, accent = (rgb(c) for c in THEMES[theme])
    page = docmodel.pdf()
    page.footer = lambda: None
    page.set_auto_page_break(False)
    for data in slides:
        page.add_page(format=(190, 338), orientation="L")
        page.set_fill_color(*back)
        page.rect(0, 0, page.w, page.h, style="F")

        def line(words, size, color):
            page.set_font("v", size=size)
            page.set_text_color(*color)
            page.set_x(20)
            page.multi_cell(page.w - 40, size * 0.55, words,
                            align="R" if docmodel.rtl(words) else "L",
                            new_x="LMARGIN", new_y="NEXT")
            page.ln(2)

        page.set_y(16)
        line(data["title"], 30, head)
        page.set_fill_color(*accent)
        page.rect(20, page.get_y(), 40, 2, style="F")
        page.ln(8)
        for point in data["points"]:
            line(f"• {point}", 17, body)
        for row in data["table"]:
            line("   |   ".join(row), 14, body)
    page.output(str(path))


def read_pptx(path: Path) -> list[dict]:
    """An older presentation as slides, to rebuild it in a new style."""
    from pptx import Presentation

    found = []
    for slide in Presentation(str(path)).slides:
        data = {"title": "", "points": [], "notes": "", "table": []}
        for shape in slide.shapes:
            if shape.has_table:
                data["table"] = [[c.text for c in row.cells] for row in shape.table.rows]
            elif shape.has_text_frame:
                words = [p.text.strip() for p in shape.text_frame.paragraphs if p.text.strip()]
                if words and not data["title"]:
                    data["title"], words = words[0], words[1:]
                data["points"] += words
        if slide.has_notes_slide:
            data["notes"] = slide.notes_slide.notes_text_frame.text
        if data["title"] or data["points"] or data["table"]:
            found.append(data)
    return found


class Presentations(Feature):
    id = "presentations"
    title = "Presentation studio"
    summary = "Slides from text, a file or a subject, as PowerPoint and PDF"
    group = "Studios"

    def __init__(self, hub) -> None:
        super().__init__(hub)
        self.theme = "Midnight"
        self.editing = -1

    def _deck(self):
        return self.store([], "presentation")

    def build(self, slides: list[dict], path: Path, theme: str) -> Path:
        if not slides:
            raise FeatureError("There are no slides yet.")
        (write_pdf if path.suffix.lower() == ".pdf" else write_pptx)(slides, path, theme)
        return path

    def tools(self) -> list[Tool]:
        async def create_presentation(args: Args) -> str:
            path = target(args["path"], Path.home() / "slides.pptx")
            if path.suffix.lower() not in (".pptx", ".pdf"):
                raise FeatureError("The name must end in .pptx or .pdf.")
            self.build(outline(args["outline"]), path, args.get("theme", "Midnight"))
            return f"Saved {path}."

        return [Tool(
            "create_presentation",
            "Make slides from a Markdown outline: '## title', '- point', 'Notes: ...', tables "
            "become charts when numeric. Saves .pptx or .pdf.",
            obj(["path", "outline"], path={"type": "string"}, outline={"type": "string"},
                theme={"type": "string", "enum": list(THEMES)}),
            Risk.MEDIUM, create_presentation)]

    def page(self):
        slides = self._deck().load()
        blocks = [
            form("draft", "Make slides", field("content", "Text or outline", "textarea")),
            form("subject", "Make with the model", field("subject", "Subject", "text")),
            form("file", "Use a file", field("path", "Document or presentation", "file")),
            items([item(f"{n + 1}. {s['title']}",
                        " · ".join(s["points"])[:200],
                        button("Edit", "edit", number=n),
                        button("Up", "move", number=n),
                        button("Remove", "remove", "Remove this slide?", number=n))
                   for n, s in enumerate(slides)], "There are no slides yet."),
        ]
        if 0 <= self.editing < len(slides):
            one = slides[self.editing]
            blocks.append(form(
                "change", "Save slide",
                field("title", "Title", "text", one["title"]),
                field("points", "Points, one per line", "textarea", "\n".join(one["points"])),
                field("notes", "Speaker notes", "textarea", one["notes"]),
                number=self.editing))
        blocks += [
            form("save", "Save presentation",
                 field("path", "File name", "text", "slides.pptx"),
                 field("theme", "Style", "select", self.theme, list(THEMES))),
            note("A name ending in .pdf makes a PDF."),
        ]
        return blocks

    def _set(self, slides: list[dict]) -> str:
        if not slides:
            raise FeatureError("There are no slides yet.")
        self.editing = -1
        self._deck().save(slides[:80])
        return f"{len(slides[:80])} slides."

    def act_draft(self, args):
        content = str(args.get("content", ""))
        if not re.search(r"(?m)^#", content):
            content = docmodel.structure(content)
        return self._set(outline(content))

    def act_subject(self, args):
        subject = str(args.get("subject", "")).strip()
        if not subject:
            raise FeatureError("Write a subject first.")
        return self._set(outline(unfenced(self.hub.ask(OUTLINE, subject[:4000]))))

    def act_file(self, args):
        path = source(args.get("path"), (".pptx", *docmodel.KINDS))
        if path.suffix.lower() == ".pptx":
            return self._set(read_pptx(path))
        return self._set(outline(docmodel.markdown(docmodel.read(path))))

    def _at(self, args) -> tuple[list, int]:
        slides, number = self._deck().load(), int(args.get("number", -1))
        if not 0 <= number < len(slides):
            raise FeatureError("That slide no longer exists.")
        return slides, number

    def act_edit(self, args):
        self.editing = self._at(args)[1]

    def act_change(self, args):
        slides, number = self._at(args)
        slides[number].update(
            title=str(args.get("title", "")),
            points=[p.strip() for p in str(args.get("points", "")).splitlines() if p.strip()],
            notes=str(args.get("notes", "")))
        self.editing = -1
        self._deck().save(json.loads(json.dumps(slides)))

    def act_move(self, args):
        slides, number = self._at(args)
        if number:
            slides[number - 1], slides[number] = slides[number], slides[number - 1]
            self._deck().save(slides)

    def act_remove(self, args):
        slides, number = self._at(args)
        del slides[number]
        self.editing = -1
        self._deck().save(slides)

    def act_save(self, args):
        theme = args.get("theme") if args.get("theme") in THEMES else self.theme
        self.theme = theme
        path = target(args.get("path"), Path.home() / "slides.pptx")
        if path.suffix.lower() not in (".pptx", ".pdf"):
            raise FeatureError("The name must end in .pptx or .pdf.")
        self.build(self._deck().load(), path, theme)
        return {"message": "Saved.", "output": str(path)}
