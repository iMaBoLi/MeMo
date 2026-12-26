"""Database explorer for SQLite files. Looking is read-only; a change is shown first,
runs only when confirmed, and the file is copied before it."""

import re
import sqlite3
from contextlib import closing
from datetime import datetime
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
from memo.features.common import source, target, unfenced
from memo.features.textactions import DATA_RULE
from memo.tools.base import Args, Risk, Tool, obj

KINDS = (".db", ".sqlite", ".sqlite3", ".db3")
SHOWN = 200
_READ = re.compile(r"^\s*(?:select|with|explain)\b", re.IGNORECASE)


def connect(path: Path, write: bool = False) -> sqlite3.Connection:
    mode = "rw" if write else "ro"
    db = sqlite3.connect(f"{path.as_uri()}?mode={mode}", uri=True, timeout=10)

    def guard(action, *_):
        # Another database file must not be opened or written through SQL.
        refused = (sqlite3.SQLITE_ATTACH, sqlite3.SQLITE_DETACH)
        return sqlite3.SQLITE_DENY if action in refused else sqlite3.SQLITE_OK

    db.set_authorizer(guard)
    steps = [0]

    def stop():
        steps[0] += 1
        return steps[0] > 20000  # about 200 million instructions

    db.set_progress_handler(stop, 10000)
    return db


def quote(name: str) -> str:
    return '"' + name.replace('"', '""') + '"'


def read(path: Path, sql: str, values: tuple = (), limit: int = SHOWN):
    try:
        with closing(connect(path)) as db:
            cursor = db.execute(sql, values)
            header = [d[0] for d in cursor.description or []]
            rows = [["(binary)" if isinstance(c, bytes) else c for c in row]
                    for row in cursor.fetchmany(limit)]
    except (sqlite3.Error, sqlite3.Warning) as error:
        raise FeatureError(f"The query failed: {error}") from error
    return header, rows


def schema(path: Path) -> dict[str, list[str]]:
    _, found = read(path, "SELECT name FROM sqlite_master WHERE type IN ('table','view') "
                          "AND name NOT LIKE 'sqlite_%' ORDER BY name", limit=500)
    return {name: [f"{row[1]} {row[2]}".strip()
                   for row in read(path, f"PRAGMA table_info({quote(name)})")[1]]
            for (name,) in found}


def search(path: Path, name: str, words: str):
    columns = [c.split(" ")[0] for c in schema(path).get(name, [])]
    if not columns:
        raise FeatureError("That table does not exist.")
    where = " OR ".join(f"CAST({quote(c)} AS TEXT) LIKE ?" for c in columns)
    return read(path, f"SELECT * FROM {quote(name)} WHERE {where}",
                tuple(f"%{words}%" for _ in columns))


def copy_of(path: Path, goal: Path) -> None:
    try:
        with closing(connect(path)) as db, closing(sqlite3.connect(goal)) as copy:
            db.set_authorizer(None)
            db.backup(copy)
    except sqlite3.Error as error:
        raise FeatureError(f"The database could not be copied: {error}") from error


def change(path: Path, sql: str) -> tuple[int, Path]:
    """Run one changing statement after copying the database. (rows, copy)"""
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S-%f")
    copy = path.with_name(f"{path.stem}.before-{stamp}{path.suffix}")
    copy_of(path, copy)
    try:
        with closing(connect(path, write=True)) as db, db:
            count = db.execute(sql).rowcount
    except (sqlite3.Error, sqlite3.Warning) as error:
        copy.unlink(missing_ok=True)
        raise FeatureError(f"The change failed and nothing was altered: {error}") from error
    return max(0, count), copy


class Database(Feature):
    id = "database"
    title = "Database explorer"
    summary = "Look into SQLite databases, search, chart and back them up"
    group = "Studios"

    def __init__(self, hub) -> None:
        super().__init__(hub)
        self.path: Path | None = None
        self.view: tuple[list, list] = ([], [])
        self.sql = self.pending = ""
        self.points: list = []

    def open(self, path: Path) -> None:
        with path.open("rb") as file:
            if file.read(16) != b"SQLite format 3\0":
                raise FeatureError("That is not a SQLite database.")
        self.path, self.view, self.sql, self.pending, self.points = path, ([], []), "", "", []

    def need(self) -> Path:
        if not self.path:
            raise FeatureError("Choose a database first.")
        return self.path

    def tools(self) -> list[Tool]:
        async def database_query(args: Args) -> str:
            path = source(args["path"], KINDS)
            if not args.get("sql"):
                return "\n".join(f"{t}({', '.join(c)})" for t, c in schema(path).items())[:4000]
            if not _READ.match(args["sql"]):
                raise FeatureError("Only reading queries are allowed here.")
            header, rows = read(path, args["sql"], limit=60)
            return "\n".join(" | ".join(map(str, r)) for r in [header, *rows])[:4000]

        return [Tool("database_query",
                     "Read a SQLite database: its tables, or the result of a SELECT.",
                     obj(["path"], path={"type": "string"}, sql={"type": "string"}), Risk.LOW,
                     database_query)]

    def page(self):
        blocks = [form("load", "Open", field("path", "SQLite database", "file"))]
        if not self.path:
            return blocks + [note("Open a database to begin.")]
        found = schema(self.path)
        names = list(found)
        blocks.append(text("\n".join(f"{t}({', '.join(c)})" for t, c in found.items())))
        if names:
            blocks.append(form("browse", "Show", field("table", "Table", "select", names[0],
                                                       names),
                               field("words", "Search for", "text")))
        blocks.append(form("query", "Run query", field("sql", "SQL", "textarea", self.sql),
                           field("request", "Or ask in your own words", "text")))
        if self.pending:
            blocks += [text(f"This changes the database:\n{self.pending}"),
                       buttons(button("Apply change", "apply",
                                      "Change the database? A copy is made first."),
                               button("Discard", "discard"))]
        if self.view[0]:
            header = self.view[0]
            blocks += [table(*self.view),
                       form("plot", "Draw chart",
                            field("label", "Labels", "select", header[0], header),
                            field("value", "Values", "select", header[-1], header)),
                       form("export", "Export data",
                            field("path", "File name", "text", "query.xlsx"))]
        if self.points:
            blocks.append(chart(self.path.name, self.points))
        blocks.append(buttons(button("Back up the database", "keep")))
        return blocks

    def act_load(self, args):
        self.open(source(args.get("path"), KINDS))

    def act_browse(self, args):
        name, words = str(args.get("table", "")), str(args.get("words", ""))
        self.view, self.points = search(self.need(), name, words), []

    def act_query(self, args):
        path = self.need()
        sql, request = str(args.get("sql", "")).strip(), str(args.get("request", "")).strip()
        if request:
            structure = "\n".join(f"{t}({', '.join(c)})" for t, c in schema(path).items())
            sql = unfenced(self.hub.ask(
                "Write one SQLite statement for the request. Answer with SQL only. " + DATA_RULE,
                f"{structure[:8000]}\n\nRequest: {request[:1000]}"))
        if not sql:
            raise FeatureError("Write a query first.")
        self.sql, self.points = sql, []
        # What a model wrote, and anything that changes, is shown and waits.
        if not _READ.match(sql):
            self.pending = sql
            return "Check the statement, then apply it."
        self.pending = ""
        self.view = read(path, sql)

    def act_apply(self, _):
        if not self.pending:
            raise FeatureError("There is no proposed change.")
        count, copy = change(self.need(), self.pending)
        self.pending, self.view = "", ([], [])
        return {"message": f"{count} rows changed.", "output": f"Copy from before: {copy}"}

    def act_discard(self, _):
        self.pending = ""

    def act_plot(self, args):
        header, rows = self.view
        label, value = (tables.column(header, args.get(k, "")) for k in ("label", "value"))
        self.points = [[str(r[label])[:24], v] for r in rows
                       if (v := tables.number(r[value])) is not None][:40]
        if not self.points:
            raise FeatureError("No numbers were found in that file.")

    def act_export(self, args):
        if not self.view[0]:
            raise FeatureError("Run a query first.")
        path = target(args.get("path"), self.need().with_name("query.xlsx"))
        tables.save(path, *self.view)
        return {"message": "Saved.", "output": str(path)}

    def act_keep(self, _):
        path = self.need()
        goal = target("", path.with_name(f"{path.stem}-backup{path.suffix}"))
        copy_of(path, goal)
        return {"message": "Saved.", "output": str(goal)}


