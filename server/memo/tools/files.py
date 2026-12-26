"""Find files by name inside the user's home folder."""

import asyncio
import os
import time
from pathlib import Path

from memo.tools.base import Args, Risk, Tool, ToolError, obj

MAX_RESULTS = 30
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


TOOLS = [
    Tool(
        "search_files",
        "Find files in the user's home folder whose name contains the given text.",
        obj(["query"], query={"type": "string"}),
        Risk.LOW,
        search_files,
    ),
]
