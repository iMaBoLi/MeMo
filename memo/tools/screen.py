"""Let the model look at the screen, or save a picture of it."""

import asyncio
import base64
from datetime import datetime
from pathlib import Path

from memo.ai.client import LLMClient, LLMError
from memo.tools import control
from memo.tools.base import Args, Risk, Tool, ToolError, obj


def capture_png() -> bytes:
    import mss
    import mss.tools

    area = control.current_monitor()
    with mss.MSS() as screen:
        image = screen.grab(area)
        return mss.tools.to_png(image.rgb, image.size)


def screenshot_tool(folder: Path) -> Tool:
    async def save_screenshot(args: Args) -> str:
        try:
            png = await asyncio.to_thread(capture_png)
        except Exception as error:  # mss raises platform-specific errors
            raise ToolError("Could not capture the screen.") from error
        folder.mkdir(parents=True, exist_ok=True)  # noqa: ASYNC240 - instant
        target = folder / f"{datetime.now():%Y-%m-%d_%H-%M-%S}.png"
        target.write_bytes(png)
        return f"Saved {target}."

    return Tool(
        "save_screenshot",
        "Save a screenshot as a file, without looking at it.",
        obj(),
        Risk.LOW,
        save_screenshot,
    )


def screen_tool(llm: LLMClient) -> Tool:
    async def see_screen(args: Args) -> str:
        try:
            png = await asyncio.to_thread(capture_png)
        except Exception as error:  # mss raises platform-specific errors
            raise ToolError("Could not capture the screen.") from error
        url = "data:image/png;base64," + base64.b64encode(png).decode()
        content = [
            {"type": "text", "text": args["question"]},
            {"type": "image_url", "image_url": {"url": url}},
        ]
        try:
            reply = await llm.complete([{"role": "user", "content": content}], [])
        except LLMError as error:
            raise ToolError(str(error)) from error
        return reply.get("content") or "Nothing to report."

    return Tool(
        "see_screen",
        "Take a screenshot and answer a question about what is on the computer's screen.",
        obj(["question"], question={"type": "string"}),
        Risk.MEDIUM,  # the screen's contents are sent to the AI provider
        see_screen,
    )
