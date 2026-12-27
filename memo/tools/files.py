"""Find, read, write, and trash files inside the user's home folder."""

import asyncio
import html
import logging
import os
import re
import shutil
import time
import zipfile
from pathlib import Path

from send2trash import send2trash

from memo.core import undo
from memo.settings.config import data_folder, protected_paths
from memo.tools.base import Args, Risk, Tool, ToolError, obj

log = logging.getLogger(__name__)

MAX_RESULTS = 30
MAX_ENTRIES = 100
MAX_READ = 4000  # characters given to the model at a time
MAX_FILE_BYTES = 2_000_000
SEARCH_SECONDS = 15
MAX_SEARCHED_BYTES = 1_000_000  # per file, when looking inside
MAX_DOCUMENT_BYTES = 10_000_000  # a Word document holds pictures too
SKIPPED_FOLDERS = {"node_modules", "AppData", "Library", "__pycache__"}


def _walk(root: Path):
    """Every visible file under a folder, until the time for searching is up."""
    deadline = time.monotonic() + SEARCH_SECONDS
    for folder, folders, files in os.walk(root):
        # Hidden folders hold credentials and caches; do not expose them to the model.
        folders[:] = [f for f in folders if not f.startswith(".") and f not in SKIPPED_FOLDERS]
        for name in files:
            if not name.startswith("."):
                yield Path(folder) / name
        if time.monotonic() > deadline:
            return


def _wanted(args: Args):
    """A test for the type and age filters."""
    kind = args.get("type", "").strip().lower().lstrip(".")
    oldest = time.time() - args["days"] * 86400 if "days" in args else 0

    def test(path: Path) -> bool:
        if kind and path.suffix.lower() != f".{kind}":
            return False
        try:
            return not oldest or path.stat().st_mtime >= oldest
        except OSError:
            return False

    return test


def _root(args: Args) -> Path:
    if not args.get("folder"):
        return Path.home()
    folder = resolve(args["folder"])
    if not folder.is_dir():
        raise ToolError("That folder does not exist.")
    return folder


def _search(root: Path, query: str, wanted) -> list[str]:
    found: list[str] = []
    for path in _walk(root):
        if query in path.name.lower() and wanted(path):
            found.append(str(path))
            if len(found) >= MAX_RESULTS:
                break
    return found


def document_text(path: Path) -> str:
    """The words of a text file or a Word document; "" when it has none to read."""
    try:
        if path.suffix.lower() == ".docx":
            if path.stat().st_size > MAX_DOCUMENT_BYTES:
                return ""
            with zipfile.ZipFile(path) as document:
                if document.getinfo("word/document.xml").file_size > MAX_DOCUMENT_BYTES:
                    return ""
                xml = document.read("word/document.xml").decode("utf-8", errors="replace")
            text = re.sub(r"<[^>]+>", "", xml.replace("</w:p>", "\n"))
            return html.unescape(text)
        with path.open("rb") as file:
            data = file.read(MAX_SEARCHED_BYTES)
    except (OSError, KeyError, zipfile.BadZipFile):
        return ""
    return "" if b"\0" in data else data.decode("utf-8", errors="replace")


def _search_inside(root: Path, query: str, wanted) -> list[str]:
    found: list[str] = []
    for path in _walk(root):
        # A link could lead out of the home folder.
        if not wanted(path) or path.is_symlink() or not path.is_file():
            continue
        for number, line in enumerate(document_text(path).splitlines(), 1):
            if (at := line.lower().find(query)) >= 0:
                excerpt = line[max(0, at - 60) : at + 100].strip()
                found.append(f"{path} (line {number}): {excerpt}")
                break
        if len(found) >= MAX_RESULTS:
            break
    return found


async def find_files(args: Args) -> str:
    query = args.get("query", "").strip().lower()
    if args.get("contents"):
        if not query:
            raise ToolError("The search text is empty.")
        found = await asyncio.to_thread(_search_inside, _root(args), query, _wanted(args))
        return "\n".join(found) if found else "No file contains that."
    if not query and not (args.get("type") or "days" in args):
        raise ToolError("The search text is empty.")
    found = await asyncio.to_thread(_search, _root(args), query, _wanted(args))
    return "\n".join(found) if found else "No matching files."


def resolve(text: str) -> Path:
    """Turn a path from the model into a real path the assistant may touch."""
    home = Path.home().resolve()
    path = Path(text).expanduser()
    path = (path if path.is_absolute() else home / path).resolve()
    if not path.is_relative_to(home):
        raise ToolError("Only files inside the home folder are allowed.")
    skipped = {name.lower() for name in SKIPPED_FOLDERS}
    parts = path.relative_to(home).parts
    if any(part.startswith(".") or part.lower() in skipped for part in parts):
        raise ToolError("Hidden and system folders are off limits.")
    # MeMo's own files hold the API key and the code that enforces these rules.
    protected = [item for item in protected_paths() if item.exists()]
    if any(part.exists() and part.samefile(item) for item in protected for part in chain(path)):
        raise ToolError("MeMo's own files are off limits.")
    return path


def chain(path: Path) -> tuple[Path, ...]:
    """A path and every folder above it."""
    return (path, *path.parents)


def journal() -> undo.Journal:
    return undo.Journal(data_folder() / "data" / "undo")


def _remember(kind: str, path: Path, before: bytes | None = None) -> None:
    try:
        journal().record(kind, path, before)
    except OSError:  # the change itself worked; only undoing it will not be offered
        log.warning("Could not keep a copy for undo", exc_info=True)


async def list_folder(args: Args) -> str:
    folder = resolve(args["path"])
    if not folder.is_dir():
        raise ToolError("That folder does not exist.")
    names = sorted(
        entry.name + ("/" if entry.is_dir() else "")
        for entry in folder.iterdir()
        if not entry.name.startswith(".")
    )
    return "\n".join(names[:MAX_ENTRIES]) or "The folder is empty."


async def read_file(args: Args) -> str:
    path = resolve(args["path"])
    if not path.is_file():
        raise ToolError("That file does not exist.")
    if path.suffix.lower() == ".docx":
        if not (text := document_text(path)):
            raise ToolError("Could not read that Word document.")
    else:
        with path.open("rb") as file:
            data = file.read(MAX_FILE_BYTES)
        if b"\0" in data:
            raise ToolError("That is not a text file.")
        text = data.decode("utf-8", errors="replace")
    offset = args.get("offset", 0)
    part = text[offset : offset + MAX_READ]
    if not part:
        return "The file is empty." if not offset else "That is past the end of the file."
    if (end := offset + len(part)) < len(text):
        part += f"\n[{len(text) - end} more characters; read again with offset {end}]"
    return part


def write_risk(args: Args) -> Risk:
    return Risk.HIGH if args.get("overwrite") else Risk.MEDIUM


async def write_file(args: Args) -> str:
    path = resolve(args["path"])
    existed = path.exists()
    before = undo.snapshot(path)
    try:
        with path.open("w" if args.get("overwrite") else "x", encoding="utf-8") as file:
            file.write(args["content"])
    except FileExistsError as error:
        raise ToolError("The file exists. Set overwrite to replace it.") from error
    except OSError as error:
        raise ToolError(f"Could not write the file: {error.strerror}") from error
    _remember("replaced" if existed else "created", path, before)
    return f"Saved {path}."


async def trash(args: Args) -> str:
    path = resolve(args["path"])
    if path == Path.home().resolve() or not path.exists():
        raise ToolError("That file or folder cannot be removed.")
    if any(item.exists() and item.resolve().is_relative_to(path) for item in protected_paths()):
        raise ToolError("That folder contains MeMo itself.")
    before = undo.snapshot(path)
    try:
        await asyncio.to_thread(send2trash, path)
    except OSError as error:
        raise ToolError("Could not move it to the trash.") from error
    _remember("trashed", path, before)
    return f"Moved {path} to the trash."


async def undo_last() -> str:
    entries = journal().entries()
    if not entries:
        raise ToolError("There is no file change to undo.")
    try:
        return await asyncio.to_thread(journal().undo, entries[0]["id"], resolve)
    except undo.UndoProblem as error:
        raise ToolError(str(error)) from error


async def move(args: Args) -> str:
    source, target = resolve(args["path"]), resolve(args["to"])
    if source == Path.home().resolve() or not source.exists():
        raise ToolError("That file or folder cannot be moved.")
    if any(item.exists() and item.resolve().is_relative_to(source) for item in protected_paths()):
        raise ToolError("That folder contains MeMo itself.")
    if target.is_dir():
        target = resolve(str(target / source.name))
    if target.exists():
        raise ToolError("Something with that name is already there.")
    try:
        await asyncio.to_thread(shutil.move, source, target)
    except OSError as error:
        raise ToolError(f"Could not move it: {error.strerror}") from error
    return f"Moved {source} to {target}."


async def new_folder(args: Args) -> str:
    path = resolve(args["path"])
    try:
        path.mkdir(parents=True, exist_ok=True)
    except OSError as error:
        raise ToolError(f"Could not create the folder: {error.strerror}") from error
    return f"Created {path}."


CHANGES = ("move", "trash", "new_folder", "undo")


def change_risk(args: Args) -> Risk:
    return {"trash": Risk.HIGH, "new_folder": Risk.LOW}.get(args.get("action"), Risk.MEDIUM)


async def change_file(args: Args) -> str:
    action = args["action"]
    if action == "undo":
        return await undo_last()
    if "path" not in args:
        raise ToolError("Give the path.")
    if action == "move":
        if "to" not in args:
            raise ToolError("Give the new path as 'to'.")
        return await move(args)
    return await (trash if action == "trash" else new_folder)(args)


_PATH = {"type": "string"}

TOOLS = [
    Tool(
        "list_folder",
        "List a folder. Paths are relative to the home folder, for example 'Desktop'.",
        obj(["path"], path=_PATH),
        Risk.LOW,
        list_folder,
        parallel=True,
    ),
    Tool(
        "find_files",
        "Find files in the home folder by part of the name, or with contents=true by words "
        "inside text and Word files. Optional: type such as 'pdf', days since changed, folder.",
        obj([], query=_PATH, contents={"type": "boolean"}, type=_PATH,
            days={"type": "integer", "minimum": 1}, folder=_PATH),
        lambda args: Risk.MEDIUM if args.get("contents") else Risk.LOW,
        find_files,
        parallel=True,
    ),
    Tool(
        "read_file",
        "Read a text or Word file, a part at a time from offset.",
        obj(["path"], path=_PATH, offset={"type": "integer", "minimum": 0}),
        Risk.MEDIUM,
        read_file,
    ),
    Tool(
        "write_file",
        "Create a text file, or replace one when overwrite is true.",
        obj(["path", "content"], path=_PATH, content=_PATH, overwrite={"type": "boolean"}),
        write_risk,
        write_file,
    ),
    Tool(
        "change_file",
        "Move or rename (to is the new path or a folder), move to the trash, make a new "
        "folder, or undo the last file change.",
        obj(["action"], action={"type": "string", "enum": list(CHANGES)}, path=_PATH,
            to=_PATH),
        change_risk,
        change_file,
    ),
]
