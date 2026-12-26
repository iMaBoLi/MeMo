"""Tool definition, risk levels, and input validation."""

from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from enum import IntEnum
from typing import Any

Args = dict[str, Any]


class Risk(IntEnum):
    LOW = 0
    MEDIUM = 1
    HIGH = 2


class ToolError(Exception):
    """A failure whose message is safe to show to the user and the model."""


_TYPES: dict[str, type] = {"string": str, "integer": int, "boolean": bool, "array": list}


@dataclass(frozen=True)
class Tool:
    name: str
    description: str
    parameters: dict[str, Any]
    risk: Risk | Callable[[Args], Risk]
    run: Callable[[Args], Awaitable[str]]
    parallel: bool = False  # changes nothing another call depends on, so may run alongside

    def risk_for(self, args: Args) -> Risk:
        return self.risk if isinstance(self.risk, Risk) else self.risk(args)

    def validate(self, args: Any) -> Args:
        if not isinstance(args, dict):
            raise ToolError("Arguments must be an object.")
        properties = self.parameters.get("properties", {})
        if unknown := set(args) - set(properties):
            raise ToolError(f"Unknown arguments: {', '.join(sorted(unknown))}")
        if missing := set(self.parameters.get("required", [])) - set(args):
            raise ToolError(f"Missing arguments: {', '.join(sorted(missing))}")
        for key, value in args.items():
            spec = properties[key]
            # type() rather than isinstance(): True must not pass as an integer.
            if type(value) is not _TYPES[spec["type"]]:
                raise ToolError(f"'{key}' must be of type {spec['type']}.")
            if "enum" in spec and value not in spec["enum"]:
                raise ToolError(f"'{key}' must be one of {spec['enum']}.")
            if "minimum" in spec and value < spec["minimum"]:
                raise ToolError(f"'{key}' is too small.")
            if "maximum" in spec and value > spec["maximum"]:
                raise ToolError(f"'{key}' is too large.")
            if spec["type"] == "array" and not all(isinstance(item, str) for item in value):
                raise ToolError(f"'{key}' must contain only strings.")
        return args

    def schema(self) -> dict[str, Any]:
        return {
            "type": "function",
            "function": {
                "name": self.name,
                "description": self.description,
                "parameters": self.parameters,
            },
        }


def obj(required: list[str] | None = None, **properties: dict[str, Any]) -> dict[str, Any]:
    """Shorthand for a JSON schema object."""
    return {"type": "object", "properties": properties, "required": required or []}
