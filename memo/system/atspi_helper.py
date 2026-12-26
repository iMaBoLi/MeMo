"""Run by the system's Python on Linux, which has the AT-SPI bindings MeMo's own may not.

usage: atspi_helper.py list WINDOW_TITLE | press WINDOW_TITLE NUMBER | fill WINDOW_TITLE NUMBER TEXT
"""

import json
import sys

import gi

gi.require_version("Atspi", "2.0")
from gi.repository import Atspi  # noqa: E402

WANTED = ("push button", "button", "toggle button", "check box", "radio button", "entry",
          "text", "password text", "menu item", "link", "combo box", "page tab", "list item")


def walk(node, depth=0, budget=None):
    budget = budget if budget is not None else [2000]
    if depth > 25 or budget[0] <= 0 or node is None:
        return
    budget[0] -= 1
    yield node
    for index in range(node.get_child_count()):
        yield from walk(node.get_child_at_index(index), depth + 1, budget)


def windows():
    desktop = Atspi.get_desktop(0)
    for i in range(desktop.get_child_count()):
        app = desktop.get_child_at_index(i)
        for j in range(app.get_child_count() if app else 0):
            if window := app.get_child_at_index(j):
                yield window


def elements(title):
    for window in windows():
        if title.lower() in (window.get_name() or "").lower():
            return [n for n in walk(window) if n.get_role_name() in WANTED
                    and n.get_state_set().contains(Atspi.StateType.SHOWING)]
    raise SystemExit("No window with that title exposes its elements.")


def main():
    verb, title = sys.argv[1], sys.argv[2]
    found = elements(title)
    if verb == "list":
        print(json.dumps([{"role": n.get_role_name(), "name": n.get_name() or ""}
                          for n in found[:150]]))
        return
    node = found[int(sys.argv[3]) - 1]
    if verb == "press":
        node.get_action_iface().do_action(0)
    else:
        if node.get_role_name() == "password text":
            raise SystemExit("MeMo does not type passwords.")
        node.get_editable_text_iface().set_text_contents(sys.argv[4])


if __name__ == "__main__":
    main()
