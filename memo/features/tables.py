"""Rows and columns from CSV, Excel and JSON files, and a safe way to question them.

A question is a plan of plain steps (where, group, agg, sort, limit); no code from a
model is ever run.
"""

import csv
import json
import statistics
from pathlib import Path

from memo.features.base import FeatureError

KINDS = (".csv", ".tsv", ".xlsx", ".json")
MAX_ROWS = 100_000
OPS = ("==", "!=", ">", ">=", "<", "<=", "contains", "empty", "not_empty")
AGGS = ("count", "sum", "mean", "min", "max")


def number(value) -> float | None:
    if isinstance(value, bool) or value is None:
        return None
    if isinstance(value, (int, float)):
        return float(value)
    try:
        return float(str(value).strip().replace(",", "").rstrip("%٪"))
    except ValueError:
        return None


def load(path: Path, sheet: str = "") -> tuple[list[str], list[list]]:
    kind = path.suffix.lower()
    if kind in (".csv", ".tsv"):
        with path.open(newline="", encoding="utf-8-sig", errors="replace") as file:
            reader = csv.reader(file, delimiter="\t" if kind == ".tsv" else ",")
            rows = [row for _, row in zip(range(MAX_ROWS + 1), reader, strict=False)]
    elif kind == ".xlsx":
        import openpyxl

        book = openpyxl.load_workbook(path, read_only=True, data_only=True)
        try:
            page = book[sheet] if sheet in book.sheetnames else book.worksheets[0]
            rows = [["" if c is None else c for c in row]
                    for row in page.iter_rows(values_only=True, max_row=MAX_ROWS + 1)]
        finally:
            book.close()
    elif kind == ".json":
        data = json.loads(path.read_text(encoding="utf-8-sig"))
        if isinstance(data, dict):
            data = next((v for v in data.values() if isinstance(v, list)), [data])
        if not isinstance(data, list) or not all(isinstance(one, dict) for one in data):
            raise FeatureError("The JSON file must hold a list of objects.")
        names = list(dict.fromkeys(key for one in data[:MAX_ROWS] for key in one))
        rows = [names] + [[one.get(name, "") for name in names] for one in data[:MAX_ROWS]]
        rows = [[json.dumps(c, ensure_ascii=False) if isinstance(c, (dict, list)) else c
                 for c in row] for row in rows]
    else:
        raise FeatureError(f"This kind of file is needed: {', '.join(KINDS)}")
    if not rows:
        raise FeatureError("The file is empty.")
    header = [str(cell) or f"column {n + 1}" for n, cell in enumerate(rows[0])]
    width = len(header)
    return header, [[*row, *[""] * width][:width] for row in rows[1:]]


def save(path: Path, header: list[str], rows: list[list]) -> None:
    kind = path.suffix.lower()
    if kind == ".csv":
        with path.open("w", newline="", encoding="utf-8-sig") as file:
            csv.writer(file).writerows([header, *[[safe_cell(c) for c in r] for r in rows]])
    elif kind == ".xlsx":
        import openpyxl

        book = openpyxl.Workbook()
        book.active.append(header)
        for row in rows:
            book.active.append([safe_cell(c) for c in row])
        polish(book.active)
        book.save(path)
    elif kind == ".json":
        path.write_text(json.dumps([dict(zip(header, row, strict=False)) for row in rows],
                                   ensure_ascii=False, indent=1, default=str), "utf-8")
    elif kind == ".pdf":
        from memo.features import docmodel

        docmodel.write([("table", [header, *[[str(c) for c in r] for r in rows[:2000]]])], path)
    else:
        raise FeatureError("Choose .xlsx, .csv, .json or .pdf.")


def safe_cell(value):
    """Text from data must not become a formula when a spreadsheet opens it."""
    if isinstance(value, str) and value[:1] in "=+-@\t\r" and number(value) is None:
        return "'" + value
    return value


def polish(page) -> None:
    """A bold frozen header, readable widths, thousands separators and a filter."""
    from openpyxl.styles import Alignment, Font, PatternFill
    from openpyxl.utils import get_column_letter

    for cell in page[1]:
        cell.font = Font(bold=True, color="FFFFFF")
        cell.fill = PatternFill("solid", fgColor="4F46E5")
        cell.alignment = Alignment(horizontal="center")
    page.freeze_panes = "A2"
    for index, column in enumerate(page.iter_cols(max_row=min(page.max_row, 500)), 1):
        widest = max(len(str(c.value or "")) for c in column)
        page.column_dimensions[get_column_letter(index)].width = min(60, max(9, widest + 3))
        for cell in column[1:]:
            if isinstance(cell.value, (int, float)) and not isinstance(cell.value, bool):
                if abs(cell.value) >= 1000:
                    cell.number_format = "#,##0.##"
    if page.max_row > 1:
        page.auto_filter.ref = page.dimensions


def column(header: list[str], name: str) -> int:
    for index, one in enumerate(header):
        if one.strip().lower() == str(name).strip().lower():
            return index
    raise FeatureError(f"There is no column named {name}.")


def matches(cell, op: str, value) -> bool:
    if op == "empty":
        return str(cell).strip() == ""
    if op == "not_empty":
        return str(cell).strip() != ""
    if op == "contains":
        return str(value).lower() in str(cell).lower()
    left, right = number(cell), number(value)
    if left is None or right is None:
        left, right = str(cell).strip().lower(), str(value).strip().lower()
    return {"==": left == right, "!=": left != right, ">": left > right, ">=": left >= right,
            "<": left < right, "<=": left <= right}[op]


def query(header: list[str], rows: list[list], plan: dict) -> tuple[list[str], list[list]]:
    """{"where": [[col, op, value]], "group": col, "agg": [fn, col], "sort": [col, "desc"],
    "limit": n}; every part is optional."""
    for name, op, *value in plan.get("where") or []:
        if op not in OPS:
            raise FeatureError(f"Unknown comparison: {op}")
        at = column(header, name)
        rows = [r for r in rows if matches(r[at], op, value[0] if value else "")]
    if plan.get("group") or plan.get("agg"):
        kind, name = (plan.get("agg") or ["count", ""])[:2]
        if kind not in AGGS:
            raise FeatureError(f"Unknown calculation: {kind}")
        groups: dict = {}
        by = column(header, plan["group"]) if plan.get("group") else None
        for row in rows:
            groups.setdefault(row[by] if by is not None else "all", []).append(row)
        at = column(header, name) if kind != "count" else 0
        out = []
        for key, members in groups.items():
            values = [v for r in members if (v := number(r[at])) is not None]
            if kind == "count":
                result = len(members)
            elif not values:
                result = ""
            else:
                function = {"sum": sum, "mean": statistics.fmean, "min": min, "max": max}[kind]
                result = round(function(values), 4)
            out.append([key, result])
        header = [plan.get("group") or "group", f"{kind} {name}".strip()]
        rows = out
    if plan.get("sort"):
        name, *way = plan["sort"]
        at = column(header, name)
        rows = sorted(rows, key=lambda r: (number(r[at]) is None, number(r[at]) or 0,
                                           str(r[at]).lower()),
                      reverse=bool(way) and way[0] == "desc")
    if limit := plan.get("limit"):
        rows = rows[:max(0, int(limit))]
    return header, rows


def profile(header: list[str], rows: list[list]) -> list[list]:
    """Per column: filled, missing, different values, and numbers where there are any."""
    found = []
    for at, name in enumerate(header):
        cells = [str(r[at]).strip() for r in rows]
        filled = [c for c in cells if c]
        values = [v for c in filled if (v := number(c)) is not None]
        row = [name, len(filled), len(cells) - len(filled), len(set(filled))]
        if values and len(values) >= len(filled) * 0.8:
            row += [round(min(values), 4), round(statistics.fmean(values), 4),
                    round(statistics.median(values), 4), round(max(values), 4)]
        else:
            row += ["", "", "", ""]
        found.append(row)
    return found


PROFILE_HEADER = ["column", "filled", "missing", "different", "min", "mean", "median", "max"]


def duplicates(rows: list[list]) -> list[int]:
    seen, found = set(), []
    for index, row in enumerate(rows):
        key = tuple(str(c).strip().lower() for c in row)
        if key in seen:
            found.append(index)
        seen.add(key)
    return found


def patterns(header: list[str], rows: list[list]) -> list[str]:
    """Outliers, strong correlations and dominant values."""
    found, numeric = [], {}
    for at, name in enumerate(header):
        values = [number(r[at]) for r in rows]
        present = [v for v in values if v is not None]
        if len(present) >= 4 and len(present) >= len(rows) * 0.8:
            numeric[name] = values
            quarters = statistics.quantiles(present, n=4)
            spread = quarters[2] - quarters[0]
            far = [v for v in present
                   if v < quarters[0] - 1.5 * spread or v > quarters[2] + 1.5 * spread]
            if far and spread:
                found.append(f"{name}: {len(far)} unusual values, such as {far[0]:g}")
        else:
            cells = [str(r[at]) for r in rows if str(r[at]).strip()]
            if len(cells) >= 4:
                top, count = max(((c, cells.count(c)) for c in set(cells[:2000])),
                                 key=lambda pair: pair[1])
                if count > len(cells) * 0.5:
                    found.append(f"{name}: mostly “{top}” ({100 * count // len(cells)}%)")
    names = list(numeric)[:12]
    for index, first in enumerate(names):
        for second in names[index + 1:]:
            pairs = [(a, b) for a, b in zip(numeric[first], numeric[second], strict=True)
                     if a is not None and b is not None]
            try:
                link = statistics.correlation(*zip(*pairs, strict=True))
            except (statistics.StatisticsError, ValueError):
                continue
            if abs(link) >= 0.8:
                way = "rise together" if link > 0 else "move opposite ways"
                found.append(f"{first} and {second} {way} (r = {link:.2f})")
    return found
