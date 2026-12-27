"""Common commands understood without the AI model, so they run at once.

A sentence must match a pattern completely. Anything else, however similar,
goes to the model: a wrong guess is worse than a slower answer.
"""

import re
from dataclasses import dataclass
from datetime import date, datetime
from urllib.parse import quote_plus

from memo.commands.catalog import APPS, SEARCHES, SHORTCUTS, SITES
from memo.core import dates
from memo.settings import words
from memo.tools.base import Args

_PUNCTUATION = re.compile(r"[.,!?;:\"'«»()%]+")
_POLITE = re.compile(r"^please | please$")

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
_MAXIMIZE = (r"maximi[sz]e (?P<name>.+)",)
_RESTORE = (r"restore (?P<name>.+)",)
_FOCUS = (r"(?:switch to|focus(?: on)?|bring up) (?P<name>.+)",)
_BRIGHTNESS = (r"(?:set )?(?:the )?brightness (?:to )?(?P<percent>\d{1,3})(?: percent)?",)
_POWER = {
    "restart": (r"(?:restart|reboot)(?: the)? (?:computer|pc)", r"restart windows"),
    "sleep": (r"(?:sleep|suspend)(?: the)? (?:computer|pc)", r"go to sleep", r"put the computer to sleep"),
    "sign_out": (r"(?:sign|log) ?out(?: of (?:the )?(?:computer|windows))?",),
}
_DATE = (r"what(?: is|s)? (?:the |todays )?date(?: today| is it)?", r"what day is (?:it|today)(?: today)?")
_NEW = (r"(?:open )?(?:a )?new (?P<name>.+) window",)
_GOTO = (r"go to (?P<name>.+)",)
_SCREENSHOT = (r"(?:take a )?screenshot",)
_NOTE = (r"(?:take a )?note(?: that)? (?P<text>.+)",)
_REMINDER = (
    r"(?:set a )?timer (?:for )?(?P<minutes>\d{1,4}) minutes?(?P<text>)",
    r"remind me in (?P<minutes>\d{1,4}) minutes?(?: to (?P<text>.+))?",
)
_TIME = (r"what(?: is|s)? (?:the )?time(?: is it)?",)
# "click save", "right click on the desktop icon", "double click report number 2"
_CLICK = re.compile(
    r"(?P<kind>double|right|middle)?[ -]?click (?:on )?(?:the (?=.))?"
    r"(?:(?P<nth>second|third|fourth|fifth) )?(?P<text>.+?)(?: number (?P<number>[1-9]))?")
_NTH = {"second": 2, "third": 3, "fourth": 4, "fifth": 5}
# More than one thing to do, or a place instead of a written label: for the model.
_NOT_A_LABEL = re.compile(r"\b(?:and|then|after|until|where|next to|below|above|here|there|it)\b")
_LABEL_WORDS = 6
_SCROLL = (r"scroll (?P<way>up|down)(?P<far> a lot)?",)
_PRESS = (r"press (?P<keys>(?:(?:ctrl|control|alt|shift|windows|win) )+(?:[a-z0-9]|enter|tab|esc"
          r"|space|delete|backspace|up|down|left|right|home|end|f\d\d?))",)
_KEY_NAMES = {"control": "ctrl", "windows": "cmd", "win": "cmd"}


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


def _target(name: str, system: str) -> tuple[str, Args] | None:
    name = name.removeprefix("the ").removesuffix(" website").removesuffix(" site")
    for title, (url, other) in SITES.items():
        if name == title.lower() or name in other:
            return "open", {"target": url}
    program = _program(name, system)
    return ("open_app", {"name": program}) if program else None


def _program(name: str, system: str) -> str | None:
    for names, programs in APPS.items():
        if name in names:
            return programs[_SYSTEMS.index(system)] or words.app(name)
    return words.app(name)


def _click(text: str) -> Instant | None:
    found = _CLICK.fullmatch(text)
    if not found:
        return None
    label = found["text"]
    if len(label.split()) > _LABEL_WORDS or _NOT_A_LABEL.search(label):
        return None
    args: Args = {"text": label}
    if found["kind"] == "double":
        args["double"] = True
    elif found["kind"]:
        args["button"] = found["kind"]
    if number := _NTH.get(found["nth"]) or int(found["number"] or 0):
        args["occurrence"] = number
    return Instant("click_text", args, "Done.")


def match(text: str, system: str) -> Instant | None:
    """The one tool call a simple sentence asks for, or None."""
    text = clean(text)
    done = "Done."

    # Exact phrases first: "close tab" is a shortcut, not a window named "tab".
    for _, phrases, keys, systems in SHORTCUTS:
        if text in phrases and system in systems:
            return Instant("press_keys", {"keys": list(keys)}, done)
    if click := _click(text):
        return click
    if found := _match(_SCROLL, text):
        notches = (15 if found["far"] else 5) * (1 if found["way"] == "down" else -1)
        return Instant("scroll", {"x": 500, "y": 500, "notches": notches}, done)
    if found := _match(_PRESS, text):
        keys = [_KEY_NAMES.get(key, key) for key in found["keys"].split()]
        return Instant("press_keys", {"keys": keys}, done)
    for wanted in (("max volume", "full volume", "volume max"), ("half volume",)):
        if text in wanted:
            percent = 50 if text == "half volume" else 100
            return Instant("system", {"action": "volume", "percent": percent}, done)
    if found := _match(_BRIGHTNESS, text):
        percent = int(found["percent"])
        if percent > 100:
            return None
        return Instant("system", {"action": "brightness", "percent": percent}, done)
    for action, patterns in _POWER.items():
        if _match(patterns, text):  # still confirmed
            return Instant("system", {"action": action}, done)
    if _match(_DATE, text):
        today = dates.spoken_date(date.today())
        return Instant("system", {"action": "info"}, f"It is {today}.")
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
    # "google drive" names a site; it is not a search for "drive".
    if text.startswith("google ") and (target := _target(text, system)) and target[0] == "open":
        return Instant(*target, done)
    for _, patterns, address, _phrase in SEARCHES:
        if found := _match(patterns, text):
            return Instant("open", {"target": address.format(quote_plus(found["q"]))}, done)
    for action, patterns in (("close", _CLOSE), ("minimize", _MINIMIZE), ("maximize", _MAXIMIZE),
                             ("restore", _RESTORE), ("focus", _FOCUS)):
        if (found := _match(patterns, text)) and (name := _program(found["name"], system)):
            return Instant("manage_window", {"name": name, "action": action}, done)
    if (found := _match(_OPEN, text) or _match(_GOTO, text)) and (
        target := _target(found["name"], system)
    ):
        return Instant(*target, done)
    return None
