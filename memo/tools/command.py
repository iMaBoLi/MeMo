"""Run an arbitrary program. Always high risk."""

from memo.tools.base import Args, Risk, Tool, ToolError, obj
from memo.tools.process import run_process


async def run_command(args: Args) -> str:
    if not args["argv"]:
        raise ToolError("The command is empty.")
    return await run_process(args["argv"], seconds=60) or "Done."


TOOLS = [
    Tool(
        "run_command",
        "Run a program with arguments, for tasks no other tool covers. No shell is used: "
        "pipes and redirects do not work. Give the program and each argument separately.",
        obj(["argv"], argv={"type": "array", "items": {"type": "string"}}),
        Risk.HIGH,
        run_command,
    ),
]
