"""Operate programs by their real buttons and fields instead of screen positions."""

import asyncio

from memo.features.base import (
    Feature,
    FeatureError,
    button,
    field,
    form,
    item,
    items,
    note,
)
from memo.system import elements, windows
from memo.tools import risk
from memo.tools.base import Args, Risk, Tool, obj


class AppSense(Feature):
    id = "appsense"
    title = "Windows and elements"
    summary = "See open windows and press their buttons by name"
    group = "Automation"

    def __init__(self, hub) -> None:
        super().__init__(hub)
        self.window = ""
        self.found: list[dict[str, str]] = []

    def read(self, title: str) -> str:
        try:
            self.found = elements.listed(title)
        except elements.ElementsError as error:
            raise FeatureError(str(error)) from error
        self.window = title
        return "\n".join(f"{n}. {one['role']} {one['name']}"
                         for n, one in enumerate(self.found, 1)) or "No elements are exposed."

    def act_on(self, verb: str, number: int, value: str = "") -> str:
        """Press or fill, then read the window again to show what came of it."""
        if not 1 <= number <= len(self.found):
            raise FeatureError("There is no element with that number. Read the page again.")
        try:
            elements.call(verb, self.window, number, value)
        except elements.ElementsError as error:
            raise FeatureError(str(error)) from error
        try:
            return "Done. The window now:\n" + self.read(self.window)
        except FeatureError:
            return "Done. The window is no longer there."

    def _press_risk(self, args: Args) -> Risk:
        number = args.get("number", 0)
        if not 1 <= number <= len(self.found):
            return Risk.MEDIUM
        return max(Risk.MEDIUM, risk.click(self.found[number - 1]["name"], self.window)[0])

    def tools(self) -> list[Tool]:
        word, number = {"type": "string"}, {"type": "integer", "minimum": 1}

        async def list_windows(args: Args) -> str:
            found = await asyncio.to_thread(windows.listed)
            return "\n".join(f"{w['program']}: {w['title']}" for w in found) or "No windows."

        async def window_elements(args: Args) -> str:
            return await asyncio.to_thread(self.read, args["window"])

        async def press_element(args: Args) -> str:
            return await asyncio.to_thread(self.act_on, "press", args["number"])

        async def fill_element(args: Args) -> str:
            return await asyncio.to_thread(self.act_on, "fill", args["number"], args["value"])

        return [
            Tool("list_windows", "The open windows and their programs.", obj(), Risk.LOW,
                 list_windows, parallel=True),
            Tool("window_elements", "The buttons and fields of a window, numbered. Prefer this "
                 "to screenshots; if it finds nothing, look at the screen instead.",
                 obj(["window"], window=word), Risk.LOW, window_elements),
            Tool("press_element", "Press an element from window_elements by number.",
                 obj(["number"], number=number), self._press_risk, press_element),
            Tool("fill_element", "Set the text of a field from window_elements.",
                 obj(["number", "value"], number=number, value=word), Risk.MEDIUM,
                 fill_element),
        ]

    def page(self):
        blocks = [form("read", "Read", field("window", "Window title", value=self.window))]
        if windows.available():
            blocks.append(items(
                [item(w["title"], w["program"], button("Read", "read", window=w["title"]))
                 for w in windows.listed()], "No windows."))
        else:
            blocks.append(note("Install wmctrl to list and arrange windows on Linux."))
        if self.found:
            blocks.append(items(
                [item(f"{n}. {one['name']}", one["role"])
                 for n, one in enumerate(self.found, 1)], ""))
        return blocks

    def act_read(self, args):
        if not str(args.get("window", "")).strip():
            raise FeatureError("Give a window title.")
        self.read(str(args["window"]).strip())
