"""Quick notes, appended to a plain text file."""

from collections import deque
from datetime import datetime
from pathlib import Path

from memo.tools.base import Args, Risk, Tool, ToolError, obj

SHOWN = 20


def note_tools(path: Path) -> list[Tool]:
    # A small local file: reading and writing it does not hold up the loop.
    async def add_note(args: Args) -> str:
        text = " ".join(args["text"].split())[:2000]
        if not text:
            raise ToolError("The note is empty.")
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("a", encoding="utf-8") as file:
            file.write(f"{datetime.now():%Y-%m-%d %H:%M}  {text}\n")
        return "Noted."

    async def read_notes(args: Args) -> str:
        if not path.is_file():  # noqa: ASYNC240
            return "There are no notes."
        with path.open(encoding="utf-8") as file:
            return "".join(deque(file, maxlen=SHOWN)) or "There are no notes."

    async def note(args: Args) -> str:
        if args["action"] == "read":
            return await read_notes(args)
        return await add_note({"text": args.get("text", "")})

    return [
        Tool(
            "note",
            "Write down a note for the user, or read the latest notes.",
            obj(["action"], action={"type": "string", "enum": ["add", "read"]},
                text={"type": "string"}),
            Risk.LOW,
            note,
        ),
    ]
