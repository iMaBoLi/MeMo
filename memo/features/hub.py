"""What the features share with each other and with the program."""

import asyncio
import logging
from pathlib import Path
from typing import Any

from memo.core.audit import redact
from memo.features import FEATURES
from memo.features.base import Feature, FeatureError
from memo.features.guides import GUIDES
from memo.settings import permissions
from memo.settings.config import data_folder

log = logging.getLogger(__name__)


class Hub:
    def __init__(self, controller) -> None:
        self.controller = controller
        self.failures: dict[str, str] = {}  # feature -> its last unexpected error
        self.features: dict[str, Feature] = {one.id: one(self) for one in FEATURES}

    @property
    def data_dir(self) -> Path:
        return data_folder()  # not load_settings(): this is asked for constantly

    def emit(self, kind: str, **data: Any) -> None:
        self.controller._emit(kind, **data)

    def command(self, text: str) -> None:
        self.controller.command(text)

    async def complete(self, system: str, text: str) -> str:
        """Ask the model for text only: it gets no tools, so what it reads cannot act."""
        llm = self.controller._llm
        if not llm:
            raise FeatureError("MeMo is not ready yet.")
        messages = [{"role": "system", "content": system}, {"role": "user", "content": text}]
        reply = await llm.complete(messages, [])
        return str(reply.get("content") or "").strip()

    def ask(self, system: str, text: str) -> str:
        """complete() for the window's threads."""
        assistant = self.controller._assistant
        if not assistant:
            raise FeatureError("MeMo is not ready yet.")
        work = asyncio.run_coroutine_threadsafe(self.complete(system, text), assistant.loop)
        try:
            return work.result(timeout=300)
        except TimeoutError as error:
            work.cancel()
            raise FeatureError("The model took too long.") from error

    def look(self, question: str, picture: str) -> str:
        """Ask the model about one picture (a data URL). Like ask(), it gets no tools."""
        assistant = self.controller._assistant
        llm = self.controller._llm
        if not assistant or not llm:
            raise FeatureError("MeMo is not ready yet.")
        content = [{"type": "text", "text": question},
                   {"type": "image_url", "image_url": {"url": picture}}]
        work = asyncio.run_coroutine_threadsafe(
            llm.complete([{"role": "user", "content": content}], []), assistant.loop)
        try:
            return str(work.result(timeout=300).get("content") or "").strip()
        except TimeoutError as error:
            work.cancel()
            raise FeatureError("The model took too long.") from error

    def run_tool(self, tool, args: dict[str, Any]) -> str:
        """Run a tool for something the user clicked in the window."""
        return asyncio.run(tool.run(args))

    def tools(self) -> list:
        return [tool for feature in self.features.values() for tool in feature.tools()]

    def failed(self, feature: str, where: str, error: BaseException) -> str:
        """Keep the technical side of a failure, for the health page and reports."""
        detail = redact(f"{feature}.{where}: {type(error).__name__}: {error}")[:500]
        self.failures[feature] = detail
        log.warning("%s.%s failed", feature, where, exc_info=error)
        return detail

    def blocked_tools(self) -> set[str]:
        return self.features["center"].blocked()

    def tick(self) -> None:
        for feature in self.features.values():
            try:
                feature.tick()
            except Exception as error:  # one feature must not stop the others
                self.failed(feature.id, "tick", error)

    def observe(self, kind: str, data: dict[str, Any]) -> None:
        for feature in self.features.values():
            try:
                feature.observe(kind, data)
            except Exception as error:
                self.failed(feature.id, "observe", error)

    def close(self) -> None:
        for feature in self.features.values():
            try:
                feature.close()
            except Exception:
                log.warning("%s failed", feature.id, exc_info=True)

    def tighten(self, levels: dict[str, str]) -> dict[str, str]:
        """The user's permissions made stricter by what is running; never wider."""
        order = permissions.LEVELS
        found = dict(levels)
        for feature in self.features.values():
            for group, level in feature.limits().items():
                if order.index(level) > order.index(found.get(group, "normal")):
                    found[group] = level
        return found

    def routine(self, sentence: str) -> list:
        for feature in self.features.values():
            try:
                if steps := feature.routine(sentence):
                    return steps
            except Exception:
                log.warning("%s failed", feature.id, exc_info=True)
        return []

    def context(self) -> str:
        return "\n".join(filter(None, (one.context() for one in self.features.values())))

    def model_for(self, text: str) -> str:
        for feature in self.features.values():
            if found := feature.model_for(text):
                return found
        return ""

    def quiet(self) -> bool:
        return any(one.quiet() for one in self.features.values())

    def wanted_hotkeys(self) -> dict:
        found: dict = {}
        for feature in self.features.values():
            found.update(feature.hotkeys())
        return found

    def allowed_tools(self) -> dict:
        """The tools as the permissions allow them now; empty until MeMo is ready."""
        controller = self.controller
        return controller._allowed(controller._tools)

    def list(self) -> list[dict[str, Any]]:
        return [
            {"id": one.id, "title": one.title, "summary": one.summary, "group": one.group,
             "live": one.live, "guide": GUIDES.get(one.id, "")}
            for one in self.features.values()
        ]
