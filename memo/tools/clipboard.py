"""Read and write the text the user copied."""

import asyncio

from memo.system import clipboard
from memo.tools.base import Args, Risk, Tool, ToolError, obj


async def read_clipboard(args: Args) -> str:
    try:
        return await asyncio.to_thread(clipboard.read) or "The clipboard holds no text."
    except clipboard.ClipboardError as error:
        raise ToolError(str(error)) from error


async def write_clipboard(args: Args) -> str:
    try:
        await asyncio.to_thread(clipboard.write, args["text"])
    except clipboard.ClipboardError as error:
        raise ToolError(str(error)) from error
    return "Copied to the clipboard."


TOOLS = [
    Tool("read_clipboard", "Read the text the user copied.", obj(), Risk.MEDIUM, read_clipboard),
    Tool(
        "write_clipboard",
        "Put text on the clipboard so the user can paste it.",
        obj(["text"], text={"type": "string"}),
        Risk.LOW,
        write_clipboard,
    ),
]
