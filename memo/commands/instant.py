"""Common commands understood without the AI model, so they run at once.

A sentence must match a pattern completely. Anything else, however similar,
goes to the model: a wrong guess is worse than a slower answer.
"""

import re
from dataclasses import dataclass
from datetime import datetime

from memo.tools.base import Args
from memo.settings import words

_PUNCTUATION = re.compile(r"[.,!?;:\"'«»()%]+")
_POLITE = re.compile(r"^please | please$")

SITES = {
    "https://www.youtube.com": ("youtube",),
    "https://www.google.com": ("google",),
    "https://github.com": ("github",),
    "https://mail.google.com": ("gmail",),
    "https://www.wikipedia.org": ("wikipedia",),
}
# spoken names -> (Windows, Linux) program
APPS = {
    ("chrome", "google chrome"): ("chrome", "google-chrome"),
    ("firefox",): ("firefox", "firefox"),
    ("calculator",): ("calc", "gnome-calculator"),
    ("notepad",): ("notepad", "gedit"),
    ("paint",): ("mspaint", None),
    ("file explorer",): ("explorer", "nautilus"),
}
_SYSTEMS = ("windows", "linux")

_OPEN = (r"open (?P<name>.+)",)
_VOLUME = (r"(?:set )?(?:the )?volume (?:to )?(?P<percent>\d{1,3})(?: percent)?",)
_MEDIA = {
    "mute": (r"mute",),
    "volume_up": (r"(?:turn (?:the )?)?volume up", r"louder"),
    "volume_down": (r"(?:turn (?:the )?)?volume down", r"quieter"),
    "play_pause": (r"(?:play|pause)(?: the)?(?: music| song| video)?",),
    "next": (r"next(?: song| track)?",),
    "previous": (r"previous(?: song| track)?",),
}
_LOCK = (r"lock(?: the)?(?: screen| computer| pc)?",)
_SHUTDOWN = (r"shut ?down(?: the)?(?: computer| pc)?",)
_CLOSE = (r"close (?P<name>.+)",)
_MINIMIZE = (r"minimi[sz]e (?P<name>.+)",)
_GOTO = (r"go to (?P<name>.+)",)
_SCREENSHOT = (r"(?:take a )?screenshot",)
_NOTE = (r"(?:take a )?note(?: that)? (?P<text>.+)",)
_REMINDER = (
    r"(?:set a )?timer (?:for )?(?P<minutes>\d{1,4}) minutes?(?P<text>)",
    r"remind me in (?P<minutes>\d{1,4}) minutes?(?: to (?P<text>.+))?",
)
_TIME = (r"what(?: is|s)? (?:the )?time(?: is it)?",)


@dataclass(frozen=True)
class Instant:
    tool: str
    args: Args
    reply: str

    def refusal(self, switched_off: bool) -> str:
        """What to say when the action did not happen."""
        if switched_off:
            return "This ability is switched off on the Access page."
        return "That did not work."


def clean(text: str) -> str:
    text = " ".join(_PUNCTUATION.sub(" ", text).lower().split())
    return _POLITE.sub("", text)


def _match(patterns: tuple[str, ...], text: str) -> re.Match[str] | None:
    return next((found for p in patterns if (found := re.fullmatch(p, text))), None)


def _spoken(name: str, names: tuple[str, ...]) -> bool:
    return name in names


def _target(name: str, system: str) -> tuple[str, Args] | None:
    for url, names in SITES.items():
        if _spoken(name, names):
            return "open", {"target": url}
    program = _program(name, system)
    return ("open_app", {"name": program}) if program else None


def _program(name: str, system: str) -> str | None:
    for names, programs in APPS.items():
        if _spoken(name, names):
            return programs[_SYSTEMS.index(system)]
    return words.app(name)


def match(text: str, system: str) -> Instant | None:
    """The one tool call a simple sentence asks for, or None."""
    text = clean(text)
    done = "Done."

    if found := _match(_VOLUME, text):
        percent = int(found["percent"])
        if percent > 100:
            return None
        return Instant("system", {"action": "volume", "percent": percent}, done)
    for action, patterns in _MEDIA.items():
        if _match(patterns, text):
            return Instant("media", {"action": action}, done)
    if _match(_LOCK, text):
        return Instant("system", {"action": "lock"}, done)
    if _match(_SHUTDOWN, text):  # still confirmed, as every power action is
        return Instant("system", {"action": "shutdown"}, done)
    if _match(_TIME, text):
        now = datetime.now().strftime("%H:%M")
        return Instant("system", {"action": "info"}, f"It is {now}.")
    if _match(_SCREENSHOT, text):
        return Instant("save_screenshot", {}, done)
    if found := _match(_NOTE, text):
        return Instant("note", {"action": "add", "text": found["text"]}, done)
    if found := _match(_REMINDER, text):
        minutes = int(found["minutes"])
        if not 1 <= minutes <= 10080:
            return None
        about = found["text"] or "Time is up"
        told = f"I will remind you in {minutes} minutes."
        args = {"action": "set", "minutes": minutes, "text": about}
        return Instant("reminder", args, told)
    for action, patterns in (("close", _CLOSE), ("minimize", _MINIMIZE)):
        if (found := _match(patterns, text)) and (name := _program(found["name"], system)):
            return Instant("manage_window", {"name": name, "action": action}, done)
    if (found := _match(_OPEN, text) or _match(_GOTO, text)) and (
        target := _target(found["name"], system)
    ):
        return Instant(*target, done)
    return None
