"""What every feature of the Toolbox is built from.

A feature holds its own logic. The window draws its page from the plain data that
page() returns, and calls the act_* methods; the model uses the tools.
"""

import json
import logging
import os
import threading
from pathlib import Path
from typing import Any

from memo.ai.client import LLMError
from memo.tools.base import Tool, ToolError

log = logging.getLogger(__name__)

Block = dict[str, Any]


class FeatureError(ToolError):
    """A failure whose message is safe to show to the user and the model."""


class Store:
    """One JSON file. A damaged one is set aside, never silently overwritten."""

    def __init__(self, path: Path, default: Any) -> None:
        self.path, self._default = path, default
        self.lock = threading.RLock()

    def load(self) -> Any:
        with self.lock:
            try:
                found = json.loads(self.path.read_text(encoding="utf-8"))
            except FileNotFoundError:
                return json.loads(json.dumps(self._default))
            except (OSError, ValueError):
                log.warning("%s is damaged; kept as .bad", self.path.name)
                os.replace(self.path, self.path.with_suffix(".bad"))
                return json.loads(json.dumps(self._default))
            if type(found) is not type(self._default):
                return json.loads(json.dumps(self._default))
            return found

    def save(self, value: Any) -> None:
        with self.lock:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            temporary = self.path.with_suffix(".tmp")
            temporary.write_text(json.dumps(value, ensure_ascii=False, indent=1), "utf-8")
            os.replace(temporary, self.path)


class Feature:
    id = ""
    title = ""
    summary = ""
    group = "Productivity"
    live = False  # the page is redrawn while it is open

    def __init__(self, hub) -> None:
        self.hub = hub
        self._busy: set[str] = set()  # actions of the page that are still running
        self._busy_lock = threading.Lock()

    def store(self, default: Any, name: str = "") -> Store:
        return Store(self.hub.data_dir / "data" / f"{name or self.id}.json", default)

    def tools(self) -> list[Tool]:
        return []

    def page(self) -> list[Block]:
        return []

    def tick(self) -> None:
        """Called once a second while MeMo runs."""

    def observe(self, kind: str, data: dict[str, Any]) -> None:
        """Called with every event the window also gets."""

    def close(self) -> None:
        """Called once, as MeMo closes."""

    def limits(self) -> dict[str, str]:
        """Permission groups this feature makes stricter right now ("ask" or "off")."""
        return {}

    def routine(self, sentence: str) -> list[tuple[str, dict]]:
        """Tool calls the sentence stands for, when it is one the user defined here."""
        return []

    def context(self) -> str:
        """Text added to what the model is told, for as long as it applies."""
        return ""

    def model_for(self, text: str) -> str:
        """A model the user chose for this command; "" for the usual one."""
        return ""

    def quiet(self) -> bool:
        """True while distractions should be held back."""
        return False

    def hotkeys(self) -> dict:
        """Global shortcuts wanted now: {combination: function}."""
        return {}

    def windows(self) -> dict[str, dict]:
        """Desktop windows wanted now: name -> {x, y, width, height, ...}."""
        return {}

    def window_view(self, name: str) -> dict[str, Any]:
        """What one of those windows draws."""
        return {}

    def window_act(self, name: str, action: str, value: str = "") -> str:
        """A click or command inside one of them; the answer is shown there."""
        return ""

    def run(self, action: str, args: dict[str, Any]) -> dict[str, Any]:
        """An action of the page. Answers {"ok", "message", "output"}."""
        method = getattr(self, f"act_{action}", None)
        if not method:
            return {"ok": False, "message": "That is not available."}
        # A second click while the first still works must not do the job twice.
        running = f"{action} {json.dumps(args, sort_keys=True, default=str)}"
        with self._busy_lock:
            if running in self._busy:
                return {"ok": False, "message": "That is already running."}
            self._busy.add(running)
        try:
            result = method(args)
        except (ToolError, LLMError) as error:
            return {"ok": False, "message": str(error)}
        except Exception as error:  # shown with its technical side, never silently lost
            detail = self.hub.failed(self.id, action, error)
            return {"ok": False, "message": "That did not work. Check the log.",
                    "output": detail}
        finally:
            with self._busy_lock:
                self._busy.discard(running)
        if isinstance(result, dict):
            return {"ok": True, **result}
        return {"ok": True, "message": result or ""}


# The blocks a page is made of.


def note(text: str) -> Block:
    return {"type": "note", "text": text}


def heading(text: str) -> Block:
    return {"type": "heading", "text": text}


def field(name: str, label: str, kind: str = "text", value: Any = "", options=None) -> Block:
    found = {"name": name, "label": label, "kind": kind, "value": value}
    if options:
        found["options"] = [
            list(one) if isinstance(one, (list, tuple)) else [one, one] for one in options
        ]
    return found


def form(action: str, submit: str, *fields: Block, **args: Any) -> Block:
    return {"type": "form", "action": action, "submit": submit, "fields": fields, "args": args}


def button(label: str, action: str, confirm: str = "", **args: Any) -> Block:
    return {"label": label, "action": action, "confirm": confirm, "args": args}


def buttons(*found: Block) -> Block:
    return {"type": "buttons", "buttons": found}


def item(title: str, detail: str = "", *found: Block, badge: str = "") -> Block:
    """title and detail are the user's data and are shown as they are."""
    return {"title": title, "detail": detail, "buttons": found, "badge": badge}


def items(found: list[Block], empty: str) -> Block:
    return {"type": "list", "items": found, "empty": empty}


def chart(title: str, points: list, kind: str = "bar") -> Block:
    return {"type": "chart", "title": title, "points": points, "kind": kind}


def text(content: str) -> Block:
    """Preformatted text that is the user's or the computer's own."""
    return {"type": "pre", "content": content}


def table(headers: list[str], rows: list[list]) -> Block:
    return {"type": "table", "headers": headers, "rows": rows}


def graph(nodes: list[dict], links: list, action: str) -> Block:
    """A map of connected names; choosing one runs the action with its label."""
    return {"type": "graph", "nodes": nodes, "links": links, "action": action}


def region(src: str, action: str, caption: str = "") -> Block:
    """A picture to drag a rectangle on; the action gets "area" as fractions of it."""
    return {"type": "region", "src": src, "action": action, "caption": caption}


def image(src: str, caption: str = "") -> Block:
    return {"type": "image", "src": src, "caption": caption}
