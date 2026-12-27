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


async def use_clipboard(args: Args) -> str:
    if args["action"] == "read":
        return await read_clipboard(args)
    if "text" not in args:
        raise ToolError("Give the text to copy.")
    return await write_clipboard(args)


TOOLS = [
    Tool(
        "clipboard",
        "Read the text the user copied, or write text to the clipboard.",
        obj(["action"], action={"type": "string", "enum": ["read", "write"]},
            text={"type": "string"}),
        lambda args: Risk.MEDIUM if args.get("action") == "read" else Risk.LOW,
        use_clipboard,
    ),
]
