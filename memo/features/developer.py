"""Developer mode: tools, model status, timings, and a report to send."""

import json
import platform
import sys
from datetime import datetime

from memo import __version__
from memo.core.audit import redact
from memo.features.base import (
    Feature,
    FeatureError,
    button,
    buttons,
    field,
    form,
    heading,
    note,
    table,
    text,
)
from memo.tools.base import Risk


class Developer(Feature):
    id = "developer"
    title = "Developer mode"
    summary = "Tool calls, timings, tokens and technical reports"
    group = "System"

    def status(self) -> list[list]:
        controller = self.hub.controller
        llm = controller._llm
        used = llm.usage if llm else {}
        requests = used.get("requests", 0)
        engine = controller._engine
        return [
            ["MeMo", __version__],
            ["Python", platform.python_version()],
            ["System", f"{platform.system()} {platform.release()}"],
            ["Phase", controller._phase],
            ["Local engine", engine.url if engine else "-"],
            ["Model requests", requests],
            ["Tokens in / out", f"{used.get('prompt', 0)} / {used.get('completion', 0)}"],
            ["Average reply ms", used.get("ms", 0) // requests if requests else 0],
            ["Last model error", llm.last_error if llm else "-"],
        ]

    def errors(self) -> str:
        path = self.hub.data_dir / "logs" / "memo.log"
        if not path.is_file():
            return ""
        with path.open("rb") as file:
            file.seek(max(0, path.stat().st_size - 8000))
            return redact(file.read().decode("utf-8", "replace"))

    def page(self):
        tools = self.hub.allowed_tools()
        steps = [
            [step["tool"], step["ms"], "ok" if step["ok"] else "failed", step["result"][:120]]
            for mission in self.hub.features["mission"].missions()[:10]
            for step in mission["steps"]
        ]
        blocks = [
            table(["Item", "Value"], self.status()),
            buttons(button("Save a technical report", "report")),
            heading("Recent tool calls"),
            table(["Tool", "ms", "Result", "Output"], steps[:30]),
            heading("Try a tool"),
        ]
        if tools:
            blocks.append(
                form(
                    "try",
                    "Run",
                    field("tool", "Tool", "select", options=sorted(tools)),
                    field("args", "Arguments as JSON", "textarea", "{}"),
                    field("approve", "I approve a risky action", "check", False),
                )
            )
        else:
            blocks.append(note("Tools can be tried once MeMo is ready."))
        blocks += [heading("Log"), text(self.errors() or "-")]
        return blocks

    def act_try(self, args):
        tool = self.hub.allowed_tools().get(str(args.get("tool")))
        if not tool:
            raise FeatureError("That tool is switched off or not available.")
        values = tool.validate(json.loads(str(args.get("args") or "{}")))
        if tool.risk_for(values) > Risk.LOW and args.get("approve") is not True:
            raise FeatureError("This is a risky action. Tick the approval box first.")
        return {"output": self.hub.run_tool(tool, values)}

    def act_report(self, args):
        folder = self.hub.data_dir / "data" / "reports"
        folder.mkdir(parents=True, exist_ok=True)
        path = folder / f"technical-{datetime.now():%Y%m%d-%H%M%S}.txt"
        rows = "\n".join(f"{name}: {value}" for name, value in self.status())
        content = f"{rows}\nfrozen: {getattr(sys, 'frozen', False)}\n\n{self.errors()}"
        path.write_text(content, encoding="utf-8")
        return {"output": str(path)}
