"""The ready-made commands the command panel offers.

A "{...}" in a phrase is a blank: the panel selects it so the user types over it.
"""

from dataclasses import asdict, dataclass


@dataclass(frozen=True)
class Entry:
    group: str
    icon: str  # the id of a symbol in the window
    title: str
    phrase: str


ENTRIES = (
    Entry("Apps", "i-window", "Open an app", "open {app}"),
    Entry("Apps", "i-window", "Open Chrome", "open chrome"),
    Entry("Apps", "i-window", "Open the calculator", "open calculator"),
    Entry("Web", "i-globe", "Open YouTube", "open youtube"),
    Entry("Web", "i-globe", "Open Gmail", "open gmail"),
    Entry("Web", "i-globe", "Search the web", "search the web for {words}"),  # noqa: E501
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
)  # fmt: skip


def entries() -> list[dict[str, str]]:
    return [asdict(entry) for entry in ENTRIES]
