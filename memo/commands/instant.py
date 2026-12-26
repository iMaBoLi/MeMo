"""Common commands understood without the AI model, so they run at once.

A sentence must match a pattern completely. Anything else, however similar,
goes to the model: a wrong guess is worse than a slower answer.
"""

import re
from dataclasses import dataclass
from datetime import datetime

from memo.tools.base import Args
from memo.voice.wake import normalize

_DIGITS = str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩", "01234567890123456789")
_PUNCTUATION = re.compile(r"[.,!?;:\"'«»()؟،؛٪%]+")
_POLITE = re.compile(r"^(?:لطفا|please) | (?:لطفا|please)$")

SITES = {
    "https://www.youtube.com": ("youtube", "یوتیوب"),
    "https://www.google.com": ("google", "گوگل"),
    "https://github.com": ("github", "گیتهاب", "گیت هاب"),
    "https://mail.google.com": ("gmail", "جیمیل"),
    "https://www.wikipedia.org": ("wikipedia", "ویکیپدیا", "ویکی پدیا"),
}
# spoken names -> (Windows, Linux, macOS) program
APPS = {
    ("chrome", "کروم", "گوگل کروم"): ("chrome", "google-chrome", "google chrome"),
    ("firefox", "فایرفاکس"): ("firefox", "firefox", "firefox"),
    ("calculator", "ماشین حساب"): ("calc", "gnome-calculator", "calculator"),
    ("notepad", "نوتپد", "نوت پد", "دفترچه یادداشت"): ("notepad", "gedit", "textedit"),
    ("paint", "پینت"): ("mspaint", None, None),
    ("file explorer", "فایل اکسپلورر"): ("explorer", "nautilus", "finder"),
}
_SYSTEMS = ("windows", "linux", "macos")

_OPEN = (
    r"(?:برنامه |سایت )?(?P<name>.+?)(?: رو| را)? (?:باز کن|باز کنید|اجرا کن)",
    r"open (?P<name>.+)",
)
_VOLUME = (
    r"(?:میزان )?صدا(?: رو| را)? (?:(?:بذار|بگذار|تنظیم کن) )?(?:روی|رو) "
    r"(?P<percent>\d{1,3})(?: درصد)?(?: (?:کن|بذار|بگذار|تنظیم کن))?",
    r"(?:set )?(?:the )?volume (?:to )?(?P<percent>\d{1,3})(?: percent)?",
)
_MEDIA = {
    "mute": (r"صدا(?: رو| را)? (?:قطع|ببند|بی صدا)(?: کن)?", r"بی ?صدا(?: کن)?", r"mute"),
    "play_pause": (
        r"(?:آهنگ|موزیک|ویدیو|فیلم)(?: رو| را)? (?:پخش|قطع|متوقف|استاپ|پلی) کن",
        r"(?:پخش|متوقف|استاپ|پلی) کن",
        r"(?:play|pause)(?: the)?(?: music| song| video)?",
    ),
    "next": (r"(?:آهنگ |موزیک |ترک )?بعدی(?: رو بذار| را بگذار)?", r"next(?: song| track)?"),
    "previous": (
        r"(?:آهنگ |موزیک |ترک )?قبلی(?: رو بذار| را بگذار)?",
        r"previous(?: song| track)?",
    ),
}
_LOCK = (
    r"(?:(?:صفحه|کامپیوتر|سیستم)(?: رو| را)? )?قفل کن",
    r"lock(?: the)?(?: screen| computer| pc)?",
)
_SCREENSHOT = (
    r"(?:یه )?(?:اسکرین ?شات|از صفحه عکس) (?:بگیر|بنداز)",
    r"(?:take a )?screenshot",
)
_NOTE = (
    r"(?:یادداشت کن|بنویس یادداشت)(?: که)? (?P<text>.+)",
    r"(?:take a )?note(?: that)? (?P<text>.+)",
)
_MINUTES = r"(?P<minutes>\d{1,4}) دقیقه"
_LATER = r" (?:دیگه|دیگر|بعد)"
_REMINDER = (
    _MINUTES + _LATER + r" (?:بهم )?(?:یادم (?:بنداز|بیار)|یادآوری کن)(?: که)?(?: (?P<text>.+))?",
    r"یادم (?:بنداز|بیار) " + _MINUTES + _LATER + r"(?: که)?(?: (?P<text>.+))?",
    r"(?:یه )?تایمر " + _MINUTES + r"(?: ای)?(?: (?:بذار|بگذار|تنظیم کن))?(?P<text>)",
    r"(?:set a )?timer (?:for )?(?P<minutes>\d{1,4}) minutes?(?P<text>)",
    r"remind me in (?P<minutes>\d{1,4}) minutes?(?: to (?P<text>.+))?",
)
_TIME = (r"(?:الان )?ساعت (?:چنده|چند است)(?: الان)?", r"what(?: is|s)? (?:the )?time(?: is it)?")


@dataclass(frozen=True)
class Instant:
    tool: str
    args: Args
    reply: str
    persian: bool = False

    def refusal(self, switched_off: bool) -> str:
        """What to say when the action did not happen."""
        if switched_off:
            if self.persian:
                return "این کار در بخش دسترسی‌ها خاموش است."
            return "This ability is switched off on the Access page."
        return "انجام نشد." if self.persian else "That did not work."


def clean(text: str) -> str:
    text = _PUNCTUATION.sub(" ", text.translate(_DIGITS))
    text = " ".join(normalize(word) for word in text.split())
    return _POLITE.sub("", text)


def _match(patterns: tuple[str, ...], text: str) -> re.Match[str] | None:
    return next((found for p in patterns if (found := re.fullmatch(p, text))), None)


def _target(name: str, system: str) -> tuple[str, Args] | None:
    for url, names in SITES.items():
        if name in (normalize(n) for n in names):
            return "open_url", {"url": url}
    for names, programs in APPS.items():
        if name in (normalize(n) for n in names):
            program = programs[_SYSTEMS.index(system)]
            return ("open_app", {"name": program}) if program else None
    return None


def match(text: str, system: str) -> Instant | None:
    """The one tool call a simple sentence asks for, or None."""
    text = clean(text)
    persian = any("\u0600" <= letter <= "\u06ff" for letter in text)
    done = "انجام شد." if persian else "Done."

    if found := _match(_VOLUME, text):
        percent = int(found["percent"])
        if percent > 100:
            return None
        return Instant("set_volume", {"percent": percent}, done, persian)
    for action, patterns in _MEDIA.items():
        if _match(patterns, text):
            return Instant("media_control", {"action": action}, done, persian)
    if _match(_LOCK, text):
        return Instant("lock_screen", {}, done, persian)
    if _match(_TIME, text):
        now = datetime.now().strftime("%H:%M")
        told = f"ساعت {now} است." if persian else f"It is {now}."
        return Instant("system_info", {}, told, persian)
    if _match(_SCREENSHOT, text):
        return Instant("save_screenshot", {}, done, persian)
    if found := _match(_NOTE, text):
        return Instant("add_note", {"text": found["text"]}, done, persian)
    if found := _match(_REMINDER, text):
        minutes = int(found["minutes"])
        if not 1 <= minutes <= 10080:
            return None
        about = found["text"] or ("وقت تمام شد" if persian else "Time is up")
        told = (
            f"باشه، {minutes} دقیقه دیگه خبرت می‌کنم."
            if persian
            else f"I will remind you in {minutes} minutes."
        )
        return Instant("set_reminder", {"minutes": minutes, "text": about}, told, persian)
    if (found := _match(_OPEN, text)) and (target := _target(found["name"], system)):
        return Instant(*target, done, persian)
    return None
