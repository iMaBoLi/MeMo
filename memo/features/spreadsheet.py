"""Spreadsheet assistant: formulas, checks, summaries and charts for Excel files.

Changes are collected and shown first; saving writes a copy and keeps the original.
"""

import re
from pathlib import Path

from memo.features import tables
from memo.features.base import (
    Feature,
    FeatureError,
    button,
    buttons,
    field,
    form,
    item,
    items,
    note,
    table,
)
from memo.features.common import source, target, unfenced
from memo.features.textactions import DATA_RULE
from memo.tools.base import Args, Risk, Tool, obj

CELL = re.compile(r"^[A-Z]{1,3}[1-9]\d{0,6}$")
ERRORS = ("#DIV/0!", "#N/A", "#NAME?", "#NULL!", "#NUM!", "#REF!", "#VALUE!")
# Formulas that reach outside the workbook.
OUTWARD = re.compile(r"\b(?:WEBSERVICE|HYPERLINK|IMPORTDATA|IMPORTXML|DDE|CALL|EXEC)\b|\|", re.I)
FUNCTIONS = {
    "SUM": "adds the numbers", "AVERAGE": "takes the mean", "COUNT": "counts numbers",
    "COUNTA": "counts filled cells", "COUNTIF": "counts cells that meet a condition",
    "SUMIF": "adds cells that meet a condition", "IF": "chooses by a condition",
    "VLOOKUP": "looks a value up in the first column of a range",
    "XLOOKUP": "looks a value up and returns the matching one",
    "INDEX": "returns the cell at a position", "MATCH": "finds the position of a value",
    "MIN": "takes the smallest", "MAX": "takes the largest", "ROUND": "rounds a number",
    "IFERROR": "gives another value when there is an error", "AND": "true when all are true",
    "OR": "true when any is true", "CONCAT": "joins texts", "LEFT": "first letters",
    "RIGHT": "last letters", "LEN": "length of a text", "TODAY": "today's date",
}
FORMULA_PROMPT = ("Write one Excel formula for the request. Answer with the formula only, "
                  "starting with =. " + DATA_RULE)


def problems(book) -> list[list[str]]:
    """[sheet, cell, what is wrong]."""
    from openpyxl.formula import Tokenizer
    from openpyxl.utils import range_boundaries

    found = []
    for page in book.worksheets:
        for row in page.iter_rows():
            for cell in row:
                value = cell.value
                if not isinstance(value, str):
                    continue
                where = [page.title, cell.coordinate]
                if value in ERRORS:
                    found.append([*where, f"shows the error {value}"])
                    continue
                if not value.startswith("="):
                    continue
                if any(error in value for error in ERRORS):
                    found.append([*where, "refers to something that is gone"])
                if value.count("(") != value.count(")"):
                    found.append([*where, "has unbalanced brackets"])
                    continue
                if re.search(r"/\s*0(?![.\d])", value):
                    found.append([*where, "divides by zero"])
                for token in Tokenizer(value).items:
                    if token.subtype != "RANGE" or "!" in token.value:
                        continue
                    try:
                        left, top, right, bottom = range_boundaries(token.value)
                    except (ValueError, TypeError):
                        continue
                    if None not in (left, top, right, bottom):
                        if left <= cell.column <= right and top <= cell.row <= bottom:
                            found.append([*where, "refers to itself"])
    return found


def explain(formula: str) -> str:
    """The functions and ranges of a formula in plain words, without a model."""
    names = dict.fromkeys(re.findall(r"([A-Z][A-Z.]+)\(", formula.upper()))
    lines = [f"{name}: {FUNCTIONS.get(name, 'a spreadsheet function')}" for name in names]
    ranges = dict.fromkeys(re.findall(r"[A-Z]+\d+(?::[A-Z]+\d+)?", formula.upper()))
    if ranges:
        lines.append(f"Cells used: {', '.join(ranges)}")
    return "\n".join(lines) or "A plain calculation."


def differences(first: Path, second: Path) -> list[list]:
    """[sheet, cell, value in the first, value in the second]."""
    import openpyxl

    one, two = openpyxl.load_workbook(first), openpyxl.load_workbook(second)
    found = []
    for name in dict.fromkeys([*one.sheetnames, *two.sheetnames]):
        if name not in one.sheetnames or name not in two.sheetnames:
            found.append([name, "", "present" if name in one.sheetnames else "",
                          "present" if name in two.sheetnames else ""])
            continue
        a, b = one[name], two[name]
        for y in range(1, min(10000, max(a.max_row, b.max_row)) + 1):
            for x in range(1, min(200, max(a.max_column, b.max_column)) + 1):
                left, right = a.cell(y, x).value, b.cell(y, x).value
                if left != right:
                    found.append([name, a.cell(y, x).coordinate,
                                  "" if left is None else str(left),
                                  "" if right is None else str(right)])
                if len(found) >= 500:
                    return found
    return found


def add_summary(book, sheet: str, group: str, value: str, kind: str) -> str:
    """A summary table (rows by one column, a calculation of another) on a new sheet."""
    page = book[sheet]
    rows = [["" if c is None else c for c in row] for row in page.iter_rows(values_only=True)]
    header = [str(c) for c in rows[0]]
    head, found = tables.query(header, rows[1:], {"group": group, "agg": [kind, value]})
    made = book.create_sheet("Summary")
    made.append(head)
    for row in found:
        made.append([tables.safe_cell(c) for c in row])
    tables.polish(made)
    return made.title


def add_chart(book, sheet: str, cells: str, kind: str) -> None:
    """A chart from a range whose first row is titles and first column labels."""
    from openpyxl.chart import BarChart, LineChart, PieChart, Reference
    from openpyxl.utils import range_boundaries

    left, top, right, bottom = range_boundaries(cells.upper())
    if None in (left, top, right, bottom) or right <= left or bottom <= top:
        raise FeatureError("Give a range such as A1:B10, with labels in its first column.")
    page = book[sheet]
    made = {"bar": BarChart, "line": LineChart, "pie": PieChart}[kind]()
    made.add_data(Reference(page, min_col=left + 1, max_col=right, min_row=top, max_row=bottom),
                  titles_from_data=True)
    made.set_categories(Reference(page, min_col=left, min_row=top + 1, max_row=bottom))
    page.add_chart(made, f"{chr(ord('A') + min(24, right + 1))}{top}")


class Spreadsheet(Feature):
    id = "spreadsheet"
    title = "Spreadsheet assistant"
    summary = "Formulas, error checks, summaries and charts for Excel"
    group = "Studios"

    def __init__(self, hub) -> None:
        super().__init__(hub)
        self.path: Path | None = None
        self.sheet = ""
        self.changes: list[tuple] = []  # waiting until the user saves
        self.suggestion = ""

    def _book(self):
        import openpyxl

        if not self.path:
            raise FeatureError("Choose a file first.")
        book = openpyxl.load_workbook(self.path)
        if self.sheet not in book.sheetnames:
            self.sheet = book.sheetnames[0]
        return book

    def apply(self, book, changes) -> None:
        for change in changes:
            kind, sheet = change[0], change[1]
            if kind == "cell":
                book[sheet][change[2]] = change[3]
            elif kind == "format":
                tables.polish(book[sheet])
            elif kind == "summary":
                add_summary(book, sheet, *change[2:])
            elif kind == "chart":
                add_chart(book, sheet, *change[2:])

    def stage(self, change: tuple) -> str:
        book = self._book()
        self.apply(book, [*self.changes, change])  # fails now rather than at save time
        self.changes.append(change)
        return "Added to the changes. Nothing is saved yet."

    def tools(self) -> list[Tool]:
        async def check_spreadsheet(args: Args) -> str:
            import openpyxl

            path = source(args["path"], (".xlsx",))
            found = problems(openpyxl.load_workbook(path))
            return "\n".join(" ".join(row) for row in found[:60]) or "No problems were found."

        async def edit_spreadsheet(args: Args) -> str:
            import openpyxl

            path = source(args["path"], (".xlsx",))
            cell, value = args["cell"].upper(), args["value"]
            if not CELL.match(cell) or (value.startswith("=") and OUTWARD.search(value)):
                raise FeatureError("That cell or formula is not allowed.")
            book = openpyxl.load_workbook(path)
            page = book[args["sheet"]] if args.get("sheet") in book.sheetnames else book.active
            number = tables.number(value)
            page[cell] = value if number is None else number
            made = target("", path)
            book.save(made)
            return f"Saved a changed copy as {made}."

        return [
            Tool("check_spreadsheet", "Find errors and broken formulas in an Excel file.",
                 obj(["path"], path={"type": "string"}), Risk.LOW, check_spreadsheet),
            Tool("edit_spreadsheet",
                 "Set one cell (value or =formula) of an Excel file; saved as a new copy.",
                 obj(["path", "cell", "value"], path={"type": "string"},
                     cell={"type": "string"}, value={"type": "string"},
                     sheet={"type": "string"}), Risk.MEDIUM, edit_spreadsheet),
        ]

    def page(self):
        blocks = [form("load", "Open", field("path", "Excel file", "file"))]
        blocks.append(form("compare", "Compare", field("first", "First file", "file"),
                           field("second", "Second file", "file")))
        blocks.append(form("explain", "Explain", field("formula", "Formula", "text")))
        blocks.append(form("formula", "Make formula",
                           field("request", "Describe the formula", "text")))
        if not self.path:
            return blocks
        book = self._book()
        self.apply(book, self.changes)
        page = book[self.sheet]
        rows = [["" if c is None else c for c in row]
                for row in page.iter_rows(values_only=True, max_row=60)]
        header = [str(c) for c in rows[0]] if rows else []
        blocks += [
            form("pick", "Show", field("sheet", "Sheet", "select", self.sheet, book.sheetnames)),
            table(header, rows[1:]) if header else note("The file is empty."),
            form("cell", "Set cell", field("cell", "Cell", "text"),
                 field("value", "Value or formula", "text", self.suggestion)),
            form("summary", "Add summary sheet",
                 field("group", "Group by", "select", "", header),
                 field("value", "Of column", "select", "", header),
                 field("agg", "Calculation", "select", "sum", list(tables.AGGS))),
            form("graph", "Add chart", field("range", "Range", "text", "A1:B10"),
                 field("kind", "Chart type", "select", "bar", ["bar", "line", "pie"])),
            buttons(button("Format cells", "format"), button("Check formulas", "check")),
            items([item(" ".join(str(part) for part in change)) for change in self.changes],
                  "No changes waiting."),
            buttons(button("Discard changes", "discard")),
            form("save", "Save a copy",
                 field("path", "File name", "text", f"{self.path.stem}-edited.xlsx")),
        ]
        return blocks

    def act_load(self, args):
        self.path = source(args.get("path"), (".xlsx",))
        self.changes, self.sheet, self.suggestion = [], "", ""
        self._book()

    def act_pick(self, args):
        self.sheet = str(args.get("sheet", ""))

    def act_cell(self, args):
        cell, value = str(args.get("cell", "")).strip().upper(), str(args.get("value", ""))
        if not CELL.match(cell):
            raise FeatureError("Give a cell such as B2.")
        if value.startswith("=") and OUTWARD.search(value):
            raise FeatureError("Formulas that reach outside the file are not added.")
        number = tables.number(value)
        self.suggestion = ""
        return self.stage(("cell", self.sheet, cell, value if number is None else number))

    def act_format(self, _):
        return self.stage(("format", self.sheet))

    def act_summary(self, args):
        return self.stage(("summary", self.sheet, args.get("group"), args.get("value"),
                           args.get("agg", "sum")))

    def act_graph(self, args):
        kind = args.get("kind") if args.get("kind") in ("bar", "line", "pie") else "bar"
        return self.stage(("chart", self.sheet, str(args.get("range", "")), kind))

    def act_check(self, _):
        book = self._book()
        self.apply(book, self.changes)
        found = problems(book)
        return {"output": "\n".join(" ".join(row) for row in found) or "No problems were found."}

    def act_discard(self, _):
        self.changes = []

    def act_save(self, args):
        book = self._book()
        self.apply(book, self.changes)
        made = target(args.get("path"), self.path.with_name(f"{self.path.stem}-edited.xlsx"))
        if made.suffix.lower() != ".xlsx":
            raise FeatureError("The name must end in .xlsx.")
        book.save(made)
        self.changes = []
        return {"message": "Saved.", "output": str(made)}

    def act_compare(self, args):
        found = differences(source(args.get("first"), (".xlsx",)),
                            source(args.get("second"), (".xlsx",)))
        return {"output": "\n".join(" | ".join(r) for r in found) or "No differences."}

    def act_explain(self, args):
        formula = str(args.get("formula", "")).strip()
        if not formula:
            raise FeatureError("Write a formula first.")
        result = explain(formula)
        try:
            result += "\n\n" + self.hub.ask(
                "Explain this spreadsheet formula simply, step by step. " + DATA_RULE, formula)
        except FeatureError:
            pass  # without a model the list of functions is the answer
        return {"output": result}

    def act_formula(self, args):
        request = str(args.get("request", "")).strip()
        if not request:
            raise FeatureError("Describe the formula first.")
        context = ""
        if self.path:
            header, rows = tables.load(self.path, self.sheet)
            context = f"Columns from A: {', '.join(header)}. {len(rows)} data rows.\n"
        formula = unfenced(self.hub.ask(FORMULA_PROMPT, context + request[:1000]))
        if not formula.startswith("=") or OUTWARD.search(formula):
            raise FeatureError("The model did not give a usable formula.")
        self.suggestion = formula
        return {"output": formula}
