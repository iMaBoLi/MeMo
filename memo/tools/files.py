"""Find, read, write, and trash files inside the user's home folder."""

import asyncio
import os
import time
from pathlib import Path

from send2trash import send2trash

from memo.settings.config import protected_paths
from memo.tools.base import Args, Risk, Tool, ToolError, obj

MAX_RESULTS = 30
MAX_ENTRIES = 100
MAX_READ = 20_000
SEARCH_SECONDS = 15
SKIPPED_FOLDERS = {"node_modules", "AppData", "Library", "__pycache__"}


def _search(root: Path, query: str) -> list[str]:
    found: list[str] = []
    deadline = time.monotonic() + SEARCH_SECONDS
    for folder, folders, files in os.walk(root):
        # Hidden folders hold credentials and caches; do not expose them to the model.
        folders[:] = [f for f in folders if not f.startswith(".") and f not in SKIPPED_FOLDERS]
        for name in files:
            if query in name.lower() and not name.startswith("."):
                found.append(os.path.join(folder, name))
                if len(found) >= MAX_RESULTS:
                    return found
        if time.monotonic() > deadline:
            break
    return found


async def search_files(args: Args) -> str:
    query = args["query"].strip().lower()
    if not query:
        raise ToolError("The search text is empty.")
    found = await asyncio.to_thread(_search, Path.home(), query)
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
    with path.open("rb") as file:
        data = file.read(MAX_READ)
    if b"\0" in data:
        raise ToolError("That is not a text file.")
    return data.decode("utf-8", errors="replace") or "The file is empty."


def write_risk(args: Args) -> Risk:
    return Risk.HIGH if args.get("overwrite") else Risk.MEDIUM


async def write_file(args: Args) -> str:
    path = resolve(args["path"])
    try:
        with path.open("w" if args.get("overwrite") else "x", encoding="utf-8") as file:
            file.write(args["content"])
    except FileExistsError as error:
        raise ToolError("The file exists. Set overwrite to replace it.") from error
    except OSError as error:
        raise ToolError(f"Could not write the file: {error.strerror}") from error
    return f"Saved {path}."


async def trash_file(args: Args) -> str:
    path = resolve(args["path"])
    if path == Path.home().resolve() or not path.exists():
        raise ToolError("That file or folder cannot be removed.")
    if any(item.exists() and item.resolve().is_relative_to(path) for item in protected_paths()):
        raise ToolError("That folder contains MeMo itself.")
    try:
        await asyncio.to_thread(send2trash, path)
    except OSError as error:
        raise ToolError("Could not move it to the trash.") from error
    return f"Moved {path} to the trash."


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
    Tool("read_file", "Read a text file.", obj(["path"], path=_PATH), Risk.MEDIUM, read_file),
    Tool(
        "write_file",
        "Create a text file, or replace one when overwrite is true.",
        obj(["path", "content"], path=_PATH, content=_PATH, overwrite={"type": "boolean"}),
        write_risk,
        write_file,
    ),
    Tool(
        "trash_file",
        "Move a file or folder to the trash.",
        obj(["path"], path=_PATH),
        Risk.HIGH,
        trash_file,
    ),
    Tool(
        "search_files",
        "Find files in the user's home folder whose name contains the given text.",
        obj(["query"], query={"type": "string"}),
        Risk.LOW,
        search_files,
        parallel=True,
    ),
]
