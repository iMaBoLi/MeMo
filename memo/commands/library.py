"""The ready-made commands the command panel offers.

A "{...}" in a phrase is a blank: the panel selects it so the user types over it.
"""

import sys
from dataclasses import asdict, dataclass

from memo.commands.catalog import APPS, SEARCHES, SHORTCUTS, SITES


@dataclass(frozen=True)
class Entry:
    group: str
    icon: str  # the id of a symbol in the window
    title: str
    phrase: str


ENTRIES = (
    Entry("Apps", "i-window", "Open an app", "open {app}"),
    Entry("Sound", "i-volume", "Set the volume", "volume {50}"),
    Entry("Sound", "i-mute", "Mute", "mute"),
    Entry("Sound", "i-play", "Play or pause", "play"),
    Entry("Sound", "i-next", "Next song", "next song"),
    Entry("Sound", "i-prev", "Previous song", "previous song"),
    Entry("Time", "i-clock", "What time is it", "what time is it"),
    Entry("Time", "i-clock", "Set a timer", "timer {10} minutes"),
    Entry("Time", "i-clock", "Remind me", "remind me in {20} minutes to drink water"),
    Entry("Notes", "i-note", "Write a note", "note {text}"),
    Entry("Notes", "i-note", "Read my notes", "read my notes"),
    Entry("Screen", "i-screen", "Take a screenshot", "take a screenshot"),
    Entry("Screen", "i-screen", "Explain the screen", "what is on my screen"),
    Entry("System", "i-lock", "Lock the screen", "lock the screen"),
    Entry("System", "i-power", "Shut down", "shut down the computer"),
    Entry("Files", "i-folder", "Find a file", "find the file {name}"),
    Entry("Sound", "i-volume", "Full volume", "max volume"),
    Entry("Sound", "i-volume", "Volume up", "volume up"),
    Entry("Sound", "i-volume", "Volume down", "volume down"),
    Entry("Time", "i-clock", "What is the date", "what is the date"),
    Entry("System", "i-sun", "Set the brightness", "brightness {70}"),
    Entry("System", "i-power", "Restart", "restart the computer"),
    Entry("System", "i-power", "Sleep", "sleep the computer"),
    Entry("System", "i-power", "Sign out", "sign out"),
    Entry("Windows", "i-window", "Switch to a window", "switch to {program}"),
    Entry("Windows", "i-window", "Close a program", "close {program}"),
    Entry("Windows", "i-window", "Maximize a program", "maximize {program}"),
    Entry("Windows", "i-window", "Minimize a program", "minimize {program}"),
    Entry("Files", "i-folder", "Open my downloads", "open the downloads folder"),
    Entry("Files", "i-folder", "Open my documents", "open the documents folder"),
    Entry("Files", "i-folder", "Open my pictures", "open the pictures folder"),
    Entry("Files", "i-folder", "Recent files", "what files did I change today"),
    Entry("Screen", "i-screen", "Summarize the screen", "summarize what is on my screen"),
    Entry("Screen", "i-screen", "Translate the screen", "translate what is on my screen into English"),
    Entry("Screen", "i-screen", "Explain the error", "explain the error on my screen"),
    Entry("Screen", "i-screen", "Reply to this", "draft a reply to the message on my screen"),
    Entry("Text", "i-edit", "Fix my clipboard text", "fix the grammar of the text in my clipboard"),
    Entry("Text", "i-edit", "Translate my clipboard", "translate the text in my clipboard into {Persian}"),
    Entry("Text", "i-edit", "Summarize my clipboard", "summarize the text in my clipboard"),
    Entry("Text", "i-edit", "Type something", "type {words}"),
)  # fmt: skip


def _ready() -> list[Entry]:
    """One entry for every site, program, search and shortcut that is built in."""
    found = [Entry("Web", "i-globe", f"Open {name}", f"open {name.lower()}") for name in SITES]
    found += [Entry("Apps", "i-window", f"Open {names[0].title()}", f"open {names[0]}")
              for names in APPS]
    found += [Entry("Search", "i-search", title, phrase) for title, _, _, phrase in SEARCHES]
    system = "windows" if sys.platform == "win32" else "linux"
    found += [Entry("Keyboard", "i-terminal", title, phrases[0])
              for title, phrases, _, systems in SHORTCUTS if system in systems]
    return found


def entries() -> list[dict[str, str]]:
    return [asdict(entry) for entry in (*ENTRIES, *_ready())]
