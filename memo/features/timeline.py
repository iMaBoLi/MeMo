"""Knowledge timeline: notes, tasks, projects, documents and commands by date."""

from datetime import date, datetime

from memo.features import corpus
from memo.features.base import (
    Feature,
    FeatureError,
    button,
    chart,
    field,
    form,
    heading,
    item,
    items,
)
from memo.features.knowledge import normalize
from memo.tools.base import Args, Risk, Tool, obj

KINDS = ["All", "Note", "Task", "Project", "Document", "Command", "Mission", "Added"]
SHOWN = 100


def day(text: str) -> str:
    try:
        return date.fromisoformat(str(text).strip()).isoformat()
    except ValueError:
        raise FeatureError("The date must be written as YYYY-MM-DD.") from None


class Timeline(Feature):
    id = "timeline"
    title = "Timeline"
    summary = "What happened when: notes, projects, documents and commands"
    group = "Knowledge"

    def __init__(self, hub) -> None:
        super().__init__(hub)
        self.filter = {"words": "", "kind": "All", "project": "", "from": "", "to": ""}

    def data(self):
        return self.store([])

    def events(self) -> list[corpus.Record]:
        own = [corpus.Record(e["date"], "Added", e.get("file") or "Added", e["text"],
                             e.get("project", "")) for e in self.data().load()]
        missions = [corpus.Record(m["started"][:16], "Mission", m["status"], m["command"])
                    for m in self.hub.features["mission"].missions()]
        documents = {}
        for record in corpus.documents(self.hub):
            documents.setdefault(record.source, record)
        found = [*own, *missions, *corpus.notes(self.hub), *corpus.tasks(self.hub),
                 *corpus.projects(self.hub), *documents.values(), *corpus.commands(self.hub)]
        return sorted((r for r in found if r.time), key=lambda r: r.time, reverse=True)

    def select(self, words="", kind="All", project="", since="", until="") -> list:
        found = self.events()
        if kind and kind != "All":
            found = [r for r in found if r.kind == kind]
        if since:
            found = [r for r in found if r.time[:10] >= day(since)]
        if until:
            found = [r for r in found if r.time[:10] <= day(until)]
        for wanted, linked in ((words, False), (project, True)):
            if wanted := normalize(str(wanted).strip()):
                found = [r for r in found
                         if wanted in normalize(f"{r.text} {r.source} {r.project}")
                         or (linked and wanted == normalize(r.project))]
        return found

    def projects(self) -> list[tuple[str, int]]:
        projects = self.hub.features["projects"]
        return [(p["name"], projects.progress(p)) for p in projects._data().load()]

    def tools(self) -> list[Tool]:
        async def search_timeline(args: Args) -> str:
            found = self.select(args.get("words", ""), since=args.get("since", ""),
                                until=args.get("until", ""))[:40]
            return "\n".join(f"{r.time} {r.kind}: {r.text[:160]}" for r in found) \
                or "Nothing found."

        word = {"type": "string"}
        return [Tool("search_timeline",
                     "Find past events (notes, tasks, documents, commands) by words and dates "
                     "(YYYY-MM-DD).", obj(words=word, since=word, until=word), Risk.LOW,
                     search_timeline, parallel=True)]

    def page(self):
        f = self.filter
        projects = self.projects()
        names = ["All", *(name for name, _ in projects)]
        blocks = [form(
            "show", "Show",
            field("words", "Search for", "text", f["words"]),
            field("kind", "Category", "select", f["kind"], KINDS),
            field("project", "Project", "select", f["project"] or "All", names),
            field("from", "From date", "text", f["from"]),
            field("to", "To date", "text", f["to"]))]
        if projects:
            blocks.append(chart("Project progress (%)", [list(p) for p in projects]))
        found = self.select(f["words"], f["kind"], f["project"], f["from"], f["to"])
        by_day: dict = {}
        for record in found[:SHOWN]:
            by_day.setdefault(record.time[:10], []).append(record)
        for when, records in by_day.items():
            rows = []
            for r in records:
                extra = [button("Remove", "remove", "Delete this?", text=r.text, date=r.time)] \
                    if r.kind == "Added" else []
                detail = " · ".join(filter(None, (r.time[11:16], r.source, r.project)))
                rows.append(item(r.text[:200], detail, *extra, badge=r.kind))
            blocks += [heading(when), items(rows, "")]
        if not found:
            blocks.append(items([], "Nothing to show."))
        blocks.append(form(
            "add", "Add",
            field("date", "Date", "text", date.today().isoformat()),
            field("text", "Note", "textarea"),
            field("project", "Project", "select", "All", names),
            field("file", "Related file", "file")))
        return blocks

    def act_show(self, args):
        chosen = {k: str(args.get(k, "")).strip() for k in self.filter}
        chosen["project"] = "" if chosen["project"] == "All" else chosen["project"]
        for edge in ("from", "to"):
            if chosen[edge]:
                day(chosen[edge])
        self.filter = chosen

    def act_add(self, args):
        words = " ".join(str(args.get("text", "")).split())[:500]
        if not words:
            raise FeatureError("The note is empty.")
        when = day(args.get("date") or datetime.now().date().isoformat())
        project = str(args.get("project", ""))
        entry = {"date": when, "text": words, "project": "" if project == "All" else project,
                 "file": str(args.get("file", "")).strip()[:300]}
        store = self.data()
        store.save([*store.load(), entry][-2000:])

    def act_remove(self, args):
        store = self.data()
        store.save([e for e in store.load()
                    if (e["date"], e["text"]) != (args.get("date"), args.get("text"))])
