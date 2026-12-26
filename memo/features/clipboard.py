"""Clipboard assistant: read and write it, and optionally keep what was copied."""

import hashlib
import re
import time

from memo.core.audit import redact
from memo.features.base import (
    Feature,
    FeatureError,
    button,
    buttons,
    field,
    form,
    item,
    items,
    note,
)
from memo.system import clipboard
from memo.tools.base import Args, Risk, Tool, obj

KEPT = 50
# One long word mixing letters and digits or signs looks like a password or a key.
_SECRETISH = re.compile(r"(?=\S*[A-Za-z])(?=\S*[\d!@#$%^&*])\S{10,}")


def looks_secret(text: str) -> bool:
    text = text.strip()
    if "PRIVATE KEY-----" in text or redact(text) != text:
        return True
    return "://" not in text and bool(_SECRETISH.fullmatch(text))


def read(selection: bool = False) -> str:
    try:
        return clipboard.read(selection)
    except clipboard.ClipboardError as error:
        raise FeatureError(str(error)) from error


def write(text: str) -> None:
    try:
        clipboard.write(text)
    except clipboard.ClipboardError as error:
        raise FeatureError(str(error)) from error


class Clipboard(Feature):
    id = "clipboard"
    title = "Clipboard"
    summary = "What you copied, ready to use again"

    def __init__(self, hub) -> None:
        super().__init__(hub)
        self._last = ""
        self._next = 0.0
        self._query = ""

    def _data(self):
        return self.store({"keep": False, "entries": []})

    def add(self, text: str) -> None:
        if not text.strip() or len(text) > 5000 or looks_secret(text):
            return
        store = self._data()
        data = store.load()
        key = hashlib.sha256(text.encode()).hexdigest()[:16]
        others = [one for one in data["entries"] if one["id"] != key]
        data["entries"] = [{"id": key, "text": text}, *others][:KEPT]
        store.save(data)

    def tick(self) -> None:
        # Reading starts a program on some systems, so not every second.
        if time.monotonic() < self._next or not self._data().load()["keep"]:
            return
        self._next = time.monotonic() + 3
        try:
            text = clipboard.read()
        except clipboard.ClipboardError:
            self._next = time.monotonic() + 60
            return
        if text != self._last:
            self._last = text
            self.add(text)

    def tools(self) -> list[Tool]:
        async def read_clipboard(args: Args) -> str:
            return read() or "The clipboard holds no text."

        async def write_clipboard(args: Args) -> str:
            write(args["text"])
            return "Copied to the clipboard."

        return [
            Tool(
                "read_clipboard",
                "Read the text the user copied.",
                obj(),
                Risk.MEDIUM,
                read_clipboard,
            ),
            Tool(
                "write_clipboard",
                "Put text on the clipboard so the user can paste it.",
                obj(["text"], text={"type": "string"}),
                Risk.LOW,
                write_clipboard,
            ),
        ]

    def page(self):
        data = self._data().load()
        return [
            note("Kept on this computer only. Text that looks like a password is not kept."),
            buttons(
                button("Stop keeping history", "keep", on=False)
                if data["keep"]
                else button("Keep a history", "keep", on=True),
                button("Delete all", "clear", "Delete this?"),
            ),
            form("find", "Search", field("query", "Find in copied text", value=self._query)),
            items(
                [
                    item(
                        one["text"][:200],
                        "",
                        button("Copy", "copy", id=one["id"]),
                        button("Delete", "delete", id=one["id"]),
                    )
                    for one in data["entries"]
                    if self._query.lower() in one["text"].lower()
                ],
                "Nothing is kept.",
            ),
        ]

    def act_find(self, args):
        self._query = str(args.get("query", ""))[:100]

    def act_keep(self, args):
        store = self._data()
        store.save({**store.load(), "keep": bool(args.get("on"))})

    def act_clear(self, args):
        store = self._data()
        store.save({**store.load(), "entries": []})

    def act_delete(self, args):
        store = self._data()
        data = store.load()
        data["entries"] = [one for one in data["entries"] if one["id"] != args.get("id")]
        store.save(data)

    def act_copy(self, args):
        for one in self._data().load()["entries"]:
            if one["id"] == args.get("id"):
                write(one["text"])
                self._last = one["text"]
                return "Copied."
        raise FeatureError("It is no longer there.")
