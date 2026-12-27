"""Save a picture of the screen."""

import asyncio
from datetime import datetime
from pathlib import Path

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
