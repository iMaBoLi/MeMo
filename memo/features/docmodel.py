"""One simple shape for documents, read from and written to Word, PDF, Markdown, text and HTML.

A document is a list of (kind, value): h1-h3, p, li, or table (a list of rows).
Everything runs on this computer.
"""

import html
import re
from pathlib import Path

FONT = Path(__file__).resolve().parent.parent / "ui" / "fonts" / "Vazirmatn.woff2"
KINDS = (".md", ".txt", ".docx", ".pdf", ".html")
_RTL = re.compile(r"[\u0590-\u08ff\ufb1d-\ufefc]")
Blocks = list[tuple[str, object]]


def rtl(text: str) -> bool:
    """Whether the first letter with a direction is right to left."""
    for letter in text:
        if _RTL.match(letter):
            return True
        if letter.isalpha():
            return False
    return False


def plain(text: str) -> str:
    """Text without Markdown's emphasis marks."""
    return re.sub(r"(\*\*|__|`)(.+?)\1", r"\2", text)


def parse(text: str) -> Blocks:
    """Markdown (or plain text) as blocks."""
    blocks: Blocks = []
    paragraph: list[str] = []
    table: list[list[str]] = []

    def flush() -> None:
        if paragraph:
            blocks.append(("p", plain(" ".join(paragraph))))
            paragraph.clear()
        if table:
            blocks.append(("table", list(table)))
            table.clear()

    for line in (line.strip() for line in text.splitlines()):
        if line.startswith("|") and line.endswith("|"):
            if paragraph:
                flush()
            cells = [plain(cell.strip()) for cell in line[1:-1].split("|")]
            if not all(re.fullmatch(r":?-{2,}:?", cell) for cell in cells):
                table.append(cells)
            continue
        if table:
            flush()
        if found := re.match(r"(#{1,3})\s+(.+)", line):
            flush()
            blocks.append((f"h{len(found[1])}", plain(found[2])))
        elif found := re.match(r"(?:[-*•]|\d+[.)])\s+(.+)", line):
            flush()
            blocks.append(("li", plain(found[1])))
        elif not line:
            flush()
        else:
            paragraph.append(line)
    flush()
    return blocks


def structure(text: str) -> str:
    """Plain text given headings and lists by its shape, without a model."""
    lines = [line.strip() for line in text.splitlines()]
    found, first = [], True
    for number, line in enumerate(lines):
        after = lines[number + 1] if number + 1 < len(lines) else ""
        alone = not number or not lines[number - 1]
        if line and alone and len(line) < 70 and not re.search(r"[.!?؟،,:؛]$", line) and (
                after or first) and not re.match(r"[-*•#|]|\d+[.)]", line):
            found.append(f"{'#' if first else '##'} {line.rstrip(':')}")
            first = False
        else:
            found.append(line)
    return "\n".join(found)


def markdown(blocks: Blocks) -> str:
    out = []
    for kind, value in blocks:
        if kind == "table":
            rows = [f"| {' | '.join(str(c) for c in row)} |" for row in value]
            if rows:
                rows.insert(1, "|" + " --- |" * len(value[0]))
            out.append("\n".join(rows))
        elif kind == "li":
            if out and out[-1].startswith("- "):
                out[-1] += f"\n- {value}"
            else:
                out.append(f"- {value}")
        else:
            out.append(("#" * int(kind[1]) + " " if kind[0] == "h" else "") + str(value))
    return "\n\n".join(out) + "\n"


def read(path: Path) -> Blocks:
    kind = path.suffix.lower()
    if kind == ".docx":
        return _read_docx(path)
    if kind == ".pdf":
        from pypdf import PdfReader

        text = "\n\n".join(page.extract_text() or "" for page in PdfReader(path).pages)
        return parse(text)
    text = path.read_text(encoding="utf-8-sig", errors="replace")
    if kind in (".html", ".htm"):
        text = re.sub(r"(?is)<(script|style).*?</\1>", "", text)
        text = re.sub(r"(?i)<h([1-3])[^>]*>", lambda m: "\n\n" + "#" * int(m[1]) + " ", text)
        text = re.sub(r"(?i)<li[^>]*>", "\n- ", text)
        text = re.sub(r"(?i)<(/p|/h\d|br|/div|/tr)[^>]*>", "\n\n", text)
        text = html.unescape(re.sub(r"<[^>]+>", "", text))
    return parse(text)


def _read_docx(path: Path) -> Blocks:
    import docx
    from docx.table import Table

    blocks: Blocks = []
    document = docx.Document(str(path))
    for part in document.iter_inner_content():
        if isinstance(part, Table):
            blocks.append(("table", [[c.text.strip() for c in row.cells] for row in part.rows]))
            continue
        text = part.text.strip()
        if not text:
            continue
        style = (part.style.name or "") if part.style is not None else ""
        if found := re.match(r"Heading (\d)|Title", style):
            blocks.append((f"h{min(3, int(found[1] or 1))}", text))
        else:
            blocks.append(("li" if style.startswith("List") else "p", text))
    return blocks


def write(blocks: Blocks, path: Path, toc: bool = False, header: str = "",
          footer: str = "") -> None:
    kind = path.suffix.lower()
    if kind == ".docx":
        _write_docx(blocks, path, toc, header, footer)
    elif kind == ".pdf":
        _write_pdf(blocks, path, toc, header, footer)
    elif kind == ".html":
        path.write_text(to_html(blocks, header, footer), "utf-8")
    elif kind in (".md", ".txt"):
        text = markdown(blocks)
        if kind == ".txt":
            text = re.sub(r"(?m)^#{1,3} ", "", text)
        path.write_text(text, "utf-8")
    else:
        raise ValueError(f"Unknown format {kind}")


def to_html(blocks: Blocks, header: str = "", footer: str = "") -> str:
    out = ['<!doctype html><meta charset="utf-8"><style>body{font-family:Vazirmatn,sans-serif;'
           "max-width:48em;margin:2em auto;line-height:1.8}table{border-collapse:collapse}"
           "td{border:1px solid #999;padding:4px 10px}</style>"]
    if header:
        out.append(f'<header dir="auto">{html.escape(header)}</header>')
    listing = False
    for kind, value in blocks:
        if (kind == "li") != listing:
            listing = not listing
            out.append("<ul>" if listing else "</ul>")
        if kind == "table":
            rows = "".join(
                "<tr>" + "".join(f'<td dir="auto">{html.escape(str(c))}</td>' for c in row)
                + "</tr>" for row in value)
            out.append(f"<table>{rows}</table>")
        else:
            out.append(f'<{kind} dir="auto">{html.escape(str(value))}</{kind}>')
    if listing:
        out.append("</ul>")
    if footer:
        out.append(f'<footer dir="auto">{html.escape(footer)}</footer>')
    return "\n".join(out)


def _field(paragraph, code: str) -> None:
    """A Word field, such as the page number, filled in by the program that opens it."""
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn

    run = paragraph.add_run()
    for kind, text in (("begin", ""), ("", code), ("separate", ""), ("", ""), ("end", "")):
        if kind:
            node = OxmlElement("w:fldChar")
            node.set(qn("w:fldCharType"), kind)
        elif text:
            node = OxmlElement("w:instrText")
            node.set(qn("xml:space"), "preserve")
            node.text = text
        else:
            continue
        run._r.append(node)


def _direct(paragraph, text: str) -> None:
    """Mark a Persian or Arabic paragraph right to left."""
    if not rtl(text):
        return
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn

    mark = OxmlElement("w:bidi")
    mark.set(qn("w:val"), "1")
    paragraph._p.get_or_add_pPr().append(mark)
    for run in paragraph.runs:
        props = run._r.get_or_add_rPr()
        props.append(OxmlElement("w:rtl"))


def _write_docx(blocks: Blocks, path: Path, toc: bool, header: str, footer: str) -> None:
    import docx

    document = docx.Document()
    section = document.sections[0]
    if header:
        section.header.paragraphs[0].text = header
        _direct(section.header.paragraphs[0], header)
    foot = section.footer.paragraphs[0]
    foot.text = f"{footer}  " if footer else ""
    _field(foot, "PAGE")
    if toc:
        titles = [(k, v) for k, v in blocks if k[0] == "h"]
        first = document.add_paragraph()
        _field(first, 'TOC \\o "1-3" \\h')  # Word refreshes it with page numbers
        for kind, value in titles:
            line = document.add_paragraph("    " * (int(kind[1]) - 1) + str(value))
            _direct(line, str(value))
        document.add_page_break()
    for kind, value in blocks:
        if kind == "table":
            if not value:
                continue
            width = max(len(row) for row in value)
            table = document.add_table(rows=len(value), cols=width, style="Table Grid")
            for y, row in enumerate(value):
                for x, cell in enumerate(row):
                    table.cell(y, x).text = str(cell)
                    _direct(table.cell(y, x).paragraphs[0], str(cell))
            continue
        if kind[0] == "h":
            made = document.add_heading(str(value), int(kind[1]))
        else:
            made = document.add_paragraph(str(value),
                                          style="List Bullet" if kind == "li" else None)
        _direct(made, str(value))
    document.save(str(path))


def pdf(header: str = "", footer: str = ""):
    """A PDF with the bundled font and text shaping, so Persian is written correctly."""
    from fpdf import FPDF

    class Page(FPDF):
        def header(self):
            if header:
                self.set_font("v", size=9)
                self.cell(0, 8, header, align="R" if rtl(header) else "L",
                          new_x="LMARGIN", new_y="NEXT")

        def footer(self):
            self.set_y(-12)
            self.set_font("v", size=9)
            self.cell(0, 8, f"{footer}  {self.page_no()}".strip(), align="C")

    made = Page()
    made.add_font("v", fname=str(FONT))
    made.set_text_shaping(True)
    made.set_font("v", size=12)
    made.set_auto_page_break(True, 18)
    return made


def _write_pdf(blocks: Blocks, path: Path, toc: bool, header: str, footer: str) -> None:
    page = pdf(header, footer)
    page.add_page()

    def line(text: str, size: int, indent: str = "") -> None:
        page.set_font("v", size=size)
        page.multi_cell(0, size * 0.6, indent + text, align="R" if rtl(text) else "L",
                        new_x="LMARGIN", new_y="NEXT", wrapmode="WORD")
        page.ln(2)

    if toc and any(k[0] == "h" for k, _ in blocks):
        def contents(doc, outline):
            for entry in outline:
                doc.set_font("v", size=12)
                label = "    " * entry.level + f"{entry.name}  ···  {entry.page_number}"
                doc.cell(0, 8, label, align="R" if rtl(entry.name) else "L",
                         new_x="LMARGIN", new_y="NEXT")

        rows = sum(k[0] == "h" for k, _ in blocks)
        page.insert_toc_placeholder(contents, pages=1 + rows // 30, allow_extra_pages=True)
    level = -1
    for kind, value in blocks:
        if kind == "table":
            if not value:
                continue
            page.set_font("v", size=10)
            width = max(len(row) for row in value)
            with page.table(first_row_as_headings=False) as table:
                for row in value:
                    made = table.row()
                    for cell in [*row, *[""] * (width - len(row))]:
                        made.cell(str(cell))
            page.ln(3)
        elif kind[0] == "h":
            level = min(int(kind[1]) - 1, level + 1)  # outline levels may not be skipped
            page.start_section(str(value), level=level)
            line(str(value), {1: 20, 2: 16, 3: 14}[int(kind[1])])
        else:
            line(str(value), 12, "" if kind == "p" else "• ")
    page.output(str(path))
