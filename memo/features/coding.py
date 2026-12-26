"""Coding studio: a project folder, its structure, proposed changes shown before they are made,
tests, comparison and undo."""

import ast
import difflib
import re
import sys
from pathlib import Path

from memo.core.undo import UndoProblem, snapshot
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
    text,
)
from memo.features.common import folder, program, run, size, unfenced
from memo.features.textactions import DATA_RULE
from memo.tools import files
from memo.tools.base import Args, Risk, Tool, ToolError, obj

SKIP = {"node_modules", "__pycache__", "venv", "dist", "build", "target", "vendor"}
CODE = {".py", ".js", ".ts", ".tsx", ".jsx", ".java", ".kt", ".c", ".h", ".cpp", ".cs", ".go",
        ".rs", ".php", ".rb", ".swift", ".html", ".css", ".sql", ".sh", ".ps1", ".toml",
        ".json", ".yml", ".yaml", ".md", ".txt"}
MAX_FILE = 200_000
MAX_FILES = 2000
CHANGE_PROMPT = (
    "You change one source file. Answer with the complete new file in one ``` block and nothing "
    "else. Keep everything the request does not ask to change. " + DATA_RULE)


def listed(root: Path) -> list[Path]:
    found = []
    for path in sorted(root.rglob("*")):
        parts = path.relative_to(root).parts
        if any(p in SKIP or p.startswith(".") for p in parts) or path.is_symlink():
            continue
        if path.is_file() and path.suffix.lower() in CODE and path.stat().st_size <= MAX_FILE:
            found.append(path)
            if len(found) >= MAX_FILES:
                break
    return found


def outline(path: Path) -> tuple[list[str], list[str]]:
    """(what the file defines, what it imports)."""
    source = path.read_text(encoding="utf-8", errors="replace")
    defines, uses = [], []
    if path.suffix == ".py":
        try:
            tree = ast.parse(source)
        except (SyntaxError, ValueError):
            return ["(has a syntax error)"], []
        for node in tree.body:
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                defines.append(node.name)
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                uses += [a.name for a in node.names]
            elif isinstance(node, ast.ImportFrom) and node.module:
                uses += [node.module, *(f"{node.module}.{a.name}" for a in node.names)]
    else:
        defines = re.findall(
            r"^\s*(?:export\s+)?(?:default\s+)?(?:async\s+)?(?:function|class|func|fn|def|struct|"
            r"interface)\s+([A-Za-z_]\w*)", source, re.MULTILINE)
        uses = re.findall(r"""(?:from|require\(|^import)\s*['"]([^'"]+)['"]""", source,
                          re.MULTILINE)
    return defines, uses


def relations(root: Path, found: list[Path]) -> dict[str, list[str]]:
    """Which file of the project uses which."""
    names = {}
    for path in found:
        relative = path.relative_to(root).with_suffix("")
        dotted = ".".join(relative.parts)
        names[dotted.removesuffix(".__init__")] = path.relative_to(root).as_posix()
        names.setdefault(relative.parts[-1], path.relative_to(root).as_posix())
    links = {}
    for path in found:
        mine = path.relative_to(root).as_posix()
        used = [names.get(u) or names.get(u.split("/")[-1].split(".")[0] if "/" in u else u)
                for u in outline(path)[1]]
        if wanted := sorted({u for u in used if u and u != mine}):
            links[mine] = wanted
    return links


def advice(root: Path, found: list[Path]) -> list[str]:
    """Structural points that can be seen without a model."""
    out = []
    links = relations(root, found)
    for path in found:
        name = path.relative_to(root).as_posix()
        lines = path.read_text(encoding="utf-8", errors="replace").count("\n")
        if lines > 600:
            out.append(f"{name} has {lines} lines; splitting it would make it easier to follow.")
        if path.suffix == ".py" and outline(path)[0] == ["(has a syntax error)"]:
            out.append(f"{name} has a syntax error.")
        for other in links.get(name, []):
            if name in links.get(other, []) and name < other:
                out.append(f"{name} and {other} import each other.")
    if not any("test" in p.name.lower() for p in found):
        out.append("No test files were found.")
    if not (root / "README.md").exists():
        out.append("There is no README.")
    return out


def test_command(root: Path) -> list[str]:
    if (root / "package.json").is_file():
        return [program("npm"), "test", "--silent"]
    if (root / "Cargo.toml").is_file():
        return [program("cargo"), "test"]
    if (root / "go.mod").is_file():
        return [program("go"), "test", "./..."]
    python = sys.executable
    for local in (root / ".venv/bin/python", root / ".venv/Scripts/python.exe"):
        if local.is_file():
            python = str(local)
    code, _ = run([python, "-c", "import pytest"], 30, root)
    return [python, "-m", "pytest", "-q"] if not code else [python, "-m", "unittest"]


class Coding(Feature):
    id = "coding"
    title = "Coding studio"
    summary = "Understand a project, change its code with a preview, test and undo"
    group = "Studios"

    def __init__(self, hub) -> None:
        super().__init__(hub)
        self.root: Path | None = None
        self.proposal: dict | None = None  # {path, old, new}
        self.result = ""

    def open(self, value) -> None:
        self.root = folder(value)
        self.proposal, self.result = None, ""

    def file(self, name: str) -> Path:
        if not self.root:
            raise FeatureError("Choose a project folder first.")
        path = files.resolve(str(self.root / str(name)))
        if not path.is_relative_to(self.root):
            raise FeatureError("That file is outside the project.")
        return path

    def diff(self) -> str:
        p = self.proposal
        return "\n".join(difflib.unified_diff(
            p["old"].splitlines(), p["new"].splitlines(), f"a/{p['path'].name}",
            f"b/{p['path'].name}", lineterm=""))

    def propose(self, name: str, content: str) -> None:
        path = self.file(name)
        if path.suffix.lower() not in CODE:
            raise FeatureError("Only source and text files can be changed here.")
        old = path.read_text(encoding="utf-8") if path.is_file() else ""
        if content and not content.endswith("\n"):
            content += "\n"
        if content == old:
            raise FeatureError("That would not change anything.")
        self.proposal = {"path": path, "old": old, "new": content}

    def apply(self) -> str:
        if not self.proposal:
            raise FeatureError("There is no proposed change.")
        path, old = self.proposal["path"], self.proposal["old"]
        now = path.read_text(encoding="utf-8") if path.is_file() else ""
        if now != old:
            raise FeatureError("The file changed since the preview. Make the proposal again.")
        existed, before = path.is_file(), snapshot(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(self.proposal["new"], encoding="utf-8", newline="")
        files.journal().record("replaced" if existed else "created", path, before)
        self.proposal = None
        return f"Changed {path.name}."

    def test(self) -> str:
        if not self.root:
            raise FeatureError("Choose a project folder first.")
        code, output = run(test_command(self.root), 600, self.root)
        head = "Tests passed." if not code else f"Tests failed (code {code})."
        self.result = f"{head}\n{output[-6000:]}"
        return self.result

    def describe(self) -> str:
        found = listed(self.root)
        links = relations(self.root, found)
        out = []
        for path in found[:300]:
            name = path.relative_to(self.root).as_posix()
            defines = outline(path)[0] if path.suffix not in (".md", ".txt", ".json") else []
            out.append(name + (f": {', '.join(defines[:12])}" if defines else ""))
            if name in links:
                out.append(f"    uses {', '.join(links[name][:8])}")
        return "\n".join(out)

    def tools(self) -> list[Tool]:
        async def project_map(args: Args) -> str:
            self.open(args["folder"])
            return self.describe()[:4000]

        async def propose_code_change(args: Args) -> str:
            self.open(args["folder"])
            self.propose(args["file"], args["content"])
            return ("The change is shown in the Coding studio and waits for the user to apply "
                    f"it.\n{self.diff()[:3000]}")

        async def run_tests(args: Args) -> str:
            import asyncio

            self.open(args["folder"])
            return (await asyncio.to_thread(self.test))[-4000:]

        return [
            Tool("project_map", "The files of a code project, what they define and use.",
                 obj(["folder"], folder={"type": "string"}), Risk.LOW, project_map),
            Tool("propose_code_change",
                 "Propose the whole new content of one file of a project; the user sees the "
                 "difference and applies it.",
                 obj(["folder", "file", "content"], folder={"type": "string"},
                     file={"type": "string"}, content={"type": "string"}),
                 Risk.LOW, propose_code_change),
            Tool("run_tests", "Run the tests of a project. This runs the project's code.",
                 obj(["folder"], folder={"type": "string"}), Risk.HIGH, run_tests),
        ]

    def page(self):
        blocks = [form("load", "Open project",
                       field("folder", "Project folder", "folder", str(self.root or "")))]
        if not self.root:
            return blocks
        found = listed(self.root)
        names = [p.relative_to(self.root).as_posix() for p in found][:500]
        total = sum(p.stat().st_size for p in found)
        blocks += [
            text(f"{len(found)} files  ·  {size(total)}"),
            buttons(button("Structure", "structure"), button("Suggestions", "suggest"),
                    button("Run tests", "test", "Run this project's tests?")),
        ]
        if names:
            blocks += [
                form("explain", "Explain", field("file", "File", "select", names[0], names)),
                form("change", "Preview change",
                     field("file", "File", "select", names[0], names),
                     field("request", "What should change", "textarea")),
            ]
        blocks.append(form("new", "Preview new file", field("file", "New file name", "text"),
                           field("request", "What should it contain", "textarea")))
        if self.proposal:
            blocks += [text(self.diff()),
                       buttons(button("Apply change", "apply"), button("Discard", "discard"))]
        recent = [e for e in files.journal().entries()
                  if Path(e["path"]).is_relative_to(self.root)][:10]
        blocks.append(items(
            [item(Path(e["path"]).name, e["time"], button("Undo", "undo", id=e["id"]))
             for e in recent], "Nothing was changed yet."))
        if self.result:
            blocks.append(text(self.result))
        blocks.append(note("Nothing is changed before you press Apply change."))
        return blocks

    def act_load(self, args):
        self.open(args.get("folder"))

    def act_structure(self, _):
        self.result = self.describe()

    def act_suggest(self, _):
        found = advice(self.root, listed(self.root))
        result = "\n".join(found) or "No structural problems stand out."
        try:
            result += "\n\n" + self.hub.ask(
                "Suggest up to five improvements to this project's architecture. " + DATA_RULE,
                self.describe()[:10000])
        except FeatureError:
            pass
        self.result = result

    def act_explain(self, args):
        path = self.file(args.get("file"))
        source = path.read_text(encoding="utf-8", errors="replace")
        self.result = self.hub.ask("Explain what this code does, briefly. " + DATA_RULE,
                                   source[:14000])

    def _change(self, args, existing: bool):
        name, request = str(args.get("file", "")).strip(), str(args.get("request", "")).strip()
        if not name or not request:
            raise FeatureError("Name the file and say what you want.")
        path = self.file(name)
        if not existing and path.exists():
            raise FeatureError("That file exists already.")
        old = path.read_text(encoding="utf-8") if existing else ""
        if len(old) > 24000:
            raise FeatureError("That file is too large for the model to rewrite.")
        reply = self.hub.ask(CHANGE_PROMPT,
                             f"File: {name}\n```\n{old}\n```\nRequest: {request[:4000]}")
        self.propose(name, unfenced(reply))

    def act_change(self, args):
        self._change(args, True)

    def act_new(self, args):
        self._change(args, False)

    def act_apply(self, _):
        return self.apply()

    def act_discard(self, _):
        self.proposal = None

    def act_test(self, _):
        self.test()

    def act_undo(self, args):
        try:
            return files.journal().undo(str(args.get("id")), files.resolve)
        except (UndoProblem, ToolError) as error:
            raise FeatureError(str(error)) from error
