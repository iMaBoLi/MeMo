"""Personal knowledge graph: who and what appears together in notes, memory and documents."""

import hashlib
import json
import math
import re
from collections import defaultdict
from itertools import combinations

from memo.features import corpus
from memo.features.base import (
    Feature,
    FeatureError,
    button,
    buttons,
    field,
    form,
    graph,
    heading,
    item,
    items,
    note,
)
from memo.features.common import json_in
from memo.features.knowledge import normalize
from memo.features.textactions import DATA_RULE
from memo.tools.base import Args, Risk, Tool, obj

MAX_DRAWN = 40
MAX_PER_PARAGRAPH = 8
_PATTERNS = (
    re.compile(r"\[\[([^\]\n]{2,60})\]\]"),
    re.compile(r"«([^»\n]{2,40})»"),
    re.compile(r"(?<![\w#])#(\w{2,40})"),
    re.compile(r"(?<![\w.])@(\w{2,40})"),
    re.compile(r"\b([\w.+-]+@[\w-]+\.[\w.-]*\w)\b"),
)
# Names in Latin script: two or more capitalised words.
_NAME = re.compile(r"\b([A-Z][a-z]+(?:[ \t]+[A-Z][a-z]+){1,3})\b")


def entities(text: str, known: list[str]) -> list[str]:
    found: dict[str, str] = {}
    for pattern in (*_PATTERNS, _NAME):
        for match in pattern.findall(text):
            found.setdefault(normalize(match).strip(), match.strip())
    plain = normalize(text)
    for name in known:
        if re.search(rf"(?<!\w){re.escape(normalize(name))}(?!\w)", plain):
            found.setdefault(normalize(name), name)
    return list(found.values())[:MAX_PER_PARAGRAPH]


def key(a: str, b: str) -> str:
    return "|".join(sorted((normalize(a), normalize(b))))


def build(records, known, renamed: dict, hidden: list, manual: list) -> dict:
    """{edge key: {"a", "b", "sources": {source: passage}}}"""
    edges: dict = {}
    names: dict[str, str] = {}

    def settle(name: str) -> str:
        name = renamed.get(normalize(name), name)
        return names.setdefault(normalize(name), name)

    def add(a: str, b: str, source: str, passage: str) -> None:
        a, b = settle(a), settle(b)
        if a == b or key(a, b) in hidden:
            return
        edge = edges.setdefault(key(a, b), {"a": a, "b": b, "sources": {}})
        edge["sources"].setdefault(source, " ".join(passage.split())[:240])

    for record in records:
        for paragraph in re.split(r"\n\s*\n", record.text):
            found = entities(paragraph, known)
            if record.project:
                found.append(record.project)
            for a, b in combinations(dict.fromkeys(found), 2):
                add(a, b, record.source, paragraph)
    for a, b, source in manual:
        add(a, b, source, f"{a} — {b}")
    return edges


def layout(names: list[str], links: list[tuple[int, int]], rounds: int = 120) -> list:
    """A small force layout in the square 0..1, the same for the same input."""
    spots = []
    for name in names:
        seed = hashlib.sha256(name.encode()).digest()
        spots.append([seed[0] / 255, seed[1] / 255])
    ideal = 1 / math.sqrt(max(1, len(names)))
    for step in range(rounds):
        moves = [[0.0, 0.0] for _ in names]
        for i, j in combinations(range(len(names)), 2):
            dx, dy = spots[i][0] - spots[j][0], spots[i][1] - spots[j][1]
            far = math.hypot(dx, dy) or 0.001
            push = ideal * ideal / far
            for axis, part in enumerate((dx, dy)):
                moves[i][axis] += part / far * push
                moves[j][axis] -= part / far * push
        for i, j in links:
            dx, dy = spots[i][0] - spots[j][0], spots[i][1] - spots[j][1]
            pull = math.hypot(dx, dy) / ideal
            for axis, part in enumerate((dx, dy)):
                moves[i][axis] -= part * pull
                moves[j][axis] += part * pull
        heat = 0.08 * (1 - step / rounds)
        for spot, move in zip(spots, moves, strict=True):
            far = math.hypot(*move) or 0.001
            for axis in (0, 1):
                gravity = (0.5 - spot[axis]) * 0.02
                spot[axis] += move[axis] / far * min(far, heat) + gravity
                spot[axis] = min(0.97, max(0.03, spot[axis]))
    return spots


class KnowledgeGraph(Feature):
    id = "graph"
    title = "Knowledge graph"
    summary = "How the people, projects and subjects in your notes and files connect"
    group = "Knowledge"

    def __init__(self, hub) -> None:
        super().__init__(hub)
        self.focus = ""
        self.words = ""
        self._cache: tuple[str, dict] = ("", {})

    def data(self):
        return self.store({"renamed": {}, "hidden": [], "manual": [], "topics": []})

    def edges(self) -> dict:
        saved = self.data().load()
        records = [*corpus.notes(self.hub), *corpus.memory(self.hub),
                   *corpus.documents(self.hub), *corpus.projects(self.hub)]
        known = [*saved["topics"], *{r.project for r in records if r.project}]
        signature = hashlib.sha256(json.dumps([records, saved, known],
                                              ensure_ascii=False).encode()).hexdigest()
        if signature != self._cache[0]:
            self._cache = (signature, build(records, known, saved["renamed"], saved["hidden"],
                                            saved["manual"]))
        return self._cache[1]

    def related(self, name: str) -> tuple[list, list]:
        """The direct connections of a name, and what lies one step further."""
        edges = self.edges()
        wanted = normalize(name)
        near = [e for e in edges.values()
                if wanted in (normalize(e["a"]), normalize(e["b"]))]
        direct = {normalize(e["a"]) for e in near} | {normalize(e["b"]) for e in near}
        further: dict = {}
        for edge in edges.values():
            a, b = normalize(edge["a"]), normalize(edge["b"])
            if wanted not in (a, b):
                for middle, end, other in ((a, b, "b"), (b, a, "a")):
                    if middle in direct and end not in direct:
                        via = edge["a" if other == "b" else "b"]
                        further.setdefault(edge[other], via)
        near.sort(key=lambda e: -len(e["sources"]))
        return near, list(further.items())[:20]

    def shown(self) -> dict:
        edges = self.edges()
        if self.focus:
            near, further = self.related(self.focus)
            picked = {key(e["a"], e["b"]) for e in near}
            picked |= {key(name, via) for name, via in further}
            edges = {k: v for k, v in edges.items() if k in picked}
        weight: dict = defaultdict(int)
        for edge in edges.values():
            for end in ("a", "b"):
                weight[edge[end]] += len(edge["sources"])
        names = sorted(weight, key=lambda n: (-weight[n], n))[:MAX_DRAWN]
        index = {n: i for i, n in enumerate(names)}
        links = [(index[e["a"]], index[e["b"]]) for e in edges.values()
                 if e["a"] in index and e["b"] in index]
        return {"names": names, "links": links, "weight": weight}

    def tools(self) -> list[Tool]:
        async def connections(args: Args) -> str:
            near, further = self.related(args["name"])
            lines = [f"{e['a']} — {e['b']} (from {', '.join(e['sources'])})" for e in near[:25]]
            lines += [f"{name} (through {via})" for name, via in further]
            return "\n".join(lines) or "Nothing is connected to it."

        return [Tool("connections",
                     "What a person, project or subject is connected to in the user's notes "
                     "and documents, with the sources.",
                     obj(["name"], name={"type": "string"}), Risk.LOW, connections,
                     parallel=True)]

    def page(self):
        shown = self.shown()
        blocks = [form("search", "Search", field("words", "Person, project or subject", "text",
                                                 self.words))]
        if self.focus:
            blocks.append(buttons(button("Show everything", "all")))
        if not shown["names"]:
            blocks.append(note("No connections yet. Add notes or documents, or connect two "
                               "names yourself."))
        else:
            spots = layout(shown["names"], shown["links"])
            blocks.append(graph(
                [{"label": n, "x": x, "y": y, "size": min(6, shown["weight"][n]),
                  "picked": normalize(n) == normalize(self.focus)}
                 for n, (x, y) in zip(shown["names"], spots, strict=True)],
                shown["links"], "focus"))
        if self.focus:
            near, further = self.related(self.focus)
            blocks += [heading("Connections"), items(
                [item(f"{e['a']} — {e['b']}",
                      "\n".join(f"{s}: {p}" for s, p in list(e["sources"].items())[:4]),
                      button("Remove", "cut", "Remove this connection?", a=e["a"], b=e["b"]))
                 for e in near[:30]], "Nothing is connected to it."),
                heading("One step further"), items(
                [item(name, via, button("Show", "focus", label=name))
                 for name, via in further], "Nothing to show."),
                form("rename", "Rename or merge", field("name", "New name", "text", self.focus))]
        blocks += [
            form("connect", "Connect", field("a", "First name", "text"),
                 field("b", "Second name", "text")),
            form("topics", "Save",
                 field("topics", "Words to always look for, one per line", "textarea",
                       "\n".join(self.data().load()["topics"]))),
            buttons(button("Find connections with AI", "extract")),
        ]
        hidden = self.data().load()["hidden"]
        if hidden:
            blocks.append(buttons(button("Bring back removed connections", "restore")))
        return blocks

    def act_search(self, args):
        self.words = str(args.get("words", "")).strip()
        if not self.words:
            self.focus = ""
            return None
        wanted = normalize(self.words)
        names = [n for e in self.edges().values() for n in (e["a"], e["b"])]
        found = sorted((n for n in names if wanted in normalize(n)), key=len)
        if not found:
            raise FeatureError("Nothing is connected to it.")
        self.focus = found[0]

    def act_focus(self, args):
        self.focus = str(args.get("label", ""))

    def act_all(self, _):
        self.focus = self.words = ""

    def act_cut(self, args):
        saved = self.data().load()
        gone = key(str(args.get("a", "")), str(args.get("b", "")))
        saved["manual"] = [m for m in saved["manual"] if key(m[0], m[1]) != gone]
        saved["hidden"] = [*saved["hidden"], gone]
        self.data().save(saved)

    def act_restore(self, _):
        saved = self.data().load()
        saved["hidden"] = []
        self.data().save(saved)

    def act_connect(self, args):
        a, b = (" ".join(str(args.get(k, "")).split())[:60] for k in ("a", "b"))
        if not a or not b or normalize(a) == normalize(b):
            raise FeatureError("Write two different names.")
        saved = self.data().load()
        saved["hidden"] = [h for h in saved["hidden"] if h != key(a, b)]
        saved["manual"].append([a, b, "Added by you"])
        self.data().save(saved)

    def act_rename(self, args):
        new = " ".join(str(args.get("name", "")).split())[:60]
        if not self.focus or not new:
            raise FeatureError("Give a new name.")
        saved = self.data().load()
        old = normalize(self.focus)
        renamed = {k: new if normalize(v) == old else v for k, v in saved["renamed"].items()}
        renamed[old] = new
        renamed.pop(normalize(new), None)
        saved["renamed"] = renamed
        self.data().save(saved)
        self.focus = new

    def act_topics(self, args):
        saved = self.data().load()
        saved["topics"] = [line.strip()[:60]
                           for line in str(args.get("topics", "")).splitlines()
                           if line.strip()][:200]
        self.data().save(saved)
        return "Saved."

    def act_extract(self, _):
        records = [*corpus.notes(self.hub)[-40:], *corpus.memory(self.hub),
                   *corpus.documents(self.hub)[:30]]
        if not records:
            raise FeatureError("No connections yet. Add notes or documents, or connect two "
                               "names yourself.")
        sources = sorted({r.source for r in records})
        listed = "\n".join(f"[{sources.index(r.source)}] {' '.join(r.text.split())[:400]}"
                           for r in records)[:12000]
        found = json_in(self.hub.ask(
            "Find people, projects and subjects that are related in these numbered passages. "
            'Answer with JSON only: [["first", "second", source number], ...]. ' + DATA_RULE,
            listed))
        saved, count = self.data().load(), 0
        have = {key(m[0], m[1]) for m in saved["manual"]}
        for entry in found if isinstance(found, list) else []:
            try:
                a, b, number = str(entry[0])[:60], str(entry[1])[:60], int(entry[2])
                source = sources[number]
            except (ValueError, TypeError, IndexError, KeyError):
                continue
            if a and b and number >= 0 and key(a, b) not in have | set(saved["hidden"]):
                saved["manual"].append([a, b, source])
                have.add(key(a, b))
                count += 1
        self.data().save(saved)
        return f"{count} connections added."
