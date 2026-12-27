"""Operating system detection and safe process execution."""

import asyncio
import contextlib
import subprocess
import sys

from memo.tools.base import ToolError

OUTPUT_LIMIT = 4000


def current_os() -> str:
    if sys.platform == "win32":
        return "windows"
    return "macos" if sys.platform == "darwin" else "linux"


async def run_process(argv: list[str], seconds: float = 30) -> str:
    """Run a program without a shell. The process is killed on timeout or cancellation."""
    try:
        process = await asyncio.create_subprocess_exec(
            *argv,
            stdin=asyncio.subprocess.DEVNULL,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.STDOUT,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
    except OSError as error:
        raise ToolError(f"Could not start '{argv[0]}': {error.strerror}") from error
    try:
        output, _ = await asyncio.wait_for(process.communicate(), seconds)
    except TimeoutError as error:
        raise ToolError(f"'{argv[0]}' timed out after {seconds:.0f}s.") from error
    finally:
        if process.returncode is None:
            process.kill()
            # Reap it now, so nothing of it is left over once the loop is gone.
            with contextlib.suppress(TimeoutError):
                await asyncio.wait_for(process.wait(), 5)
    text = output.decode(errors="replace").strip()[:OUTPUT_LIMIT]
    if process.returncode != 0:
        raise ToolError(f"'{argv[0]}' failed with code {process.returncode}: {text}")
    return text
