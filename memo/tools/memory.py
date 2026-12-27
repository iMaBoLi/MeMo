"""Things the user asked MeMo to remember between sessions."""

import json
from pathlib import Path

from memo.core import atomic
from memo.tools.base import Args, Risk, Tool, ToolError, obj

MAX_FACTS = 50
MAX_LENGTH = 300


class Memory:
    def __init__(self, path: Path) -> None:
        self._path = path

    def facts(self) -> list[str]:
        if not self._path.is_file():
            return []
        return json.loads(self._path.read_text(encoding="utf-8"))

    def _save(self, facts: list[str]) -> None:
        self._path.parent.mkdir(parents=True, exist_ok=True)
        atomic.write_text(self._path, json.dumps(facts, ensure_ascii=False, indent=2))

    def add(self, text: str) -> None:
        fact = " ".join(text.split())
        facts = self.facts()
        if not fact or len(fact) > MAX_LENGTH:
            raise ToolError("The fact is empty or too long.")
        if len(facts) >= MAX_FACTS:
            raise ToolError("Memory is full. Forget something first.")
        self._save([*facts, fact])

    def remove(self, number: int) -> str:
        facts = self.facts()
        if not 1 <= number <= len(facts):
            raise ToolError("There is no memory with that number.")
        removed = facts.pop(number - 1)
        self._save(facts)
        return removed

    def tools(self) -> list[Tool]:
        async def memory(args: Args) -> str:
            if args["action"] == "remember":
                if "fact" not in args:
                    raise ToolError("Give the fact.")
                self.add(args["fact"])
                return "Remembered."
            if "number" not in args:
                raise ToolError("Give the number of the memory.")
            return f"Forgot: {self.remove(args['number'])}"

        return [
            # Confirmed, so that text read from a file cannot plant lasting instructions.
            Tool(
                "memory",
                "Remember a lasting fact or preference the user asks you to keep, or forget "
                "one by its number.",
                obj(["action"], action={"type": "string", "enum": ["remember", "forget"]},
                    fact={"type": "string"}, number={"type": "integer", "minimum": 1}),
                Risk.MEDIUM,
                memory,
            ),
        ]
