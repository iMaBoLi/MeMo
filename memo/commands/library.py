"""The ready-made commands the command panel offers, in the languages it can type.

A "{...}" in a phrase is a blank: the panel selects it so the user types over it.
"""

from dataclasses import asdict, dataclass


@dataclass(frozen=True)
class Entry:
    group: str
    icon: str  # the id of a symbol in the window
    title: str  # always English, like the rest of the window
    english: str
    persian: str


ENTRIES = (
    Entry("Apps", "i-window", "Open an app", "open {app}", "{برنامه} رو باز کن"),
    Entry("Apps", "i-window", "Open Chrome", "open chrome", "کروم رو باز کن"),
    Entry("Apps", "i-window", "Open the calculator", "open calculator", "ماشین حساب رو باز کن"),
    Entry("Web", "i-globe", "Open YouTube", "open youtube", "یوتیوب رو باز کن"),
    Entry("Web", "i-globe", "Open Gmail", "open gmail", "جیمیل رو باز کن"),
    Entry("Web", "i-globe", "Search the web", "search the web for {words}", "تو گوگل {عبارت} رو جستجو کن"),  # noqa: E501
    Entry("Sound", "i-volume", "Set the volume", "volume {50}", "صدا رو بذار روی {۵۰}"),
    Entry("Sound", "i-mute", "Mute", "mute", "صدا رو قطع کن"),
    Entry("Sound", "i-play", "Play or pause", "play", "پخش کن"),
    Entry("Sound", "i-next", "Next song", "next song", "آهنگ بعدی"),
    Entry("Sound", "i-prev", "Previous song", "previous song", "آهنگ قبلی"),
    Entry("Time", "i-clock", "What time is it", "what time is it", "الان ساعت چنده"),
    Entry("Time", "i-clock", "Set a timer", "timer {10} minutes", "تایمر {۱۰} دقیقه"),
    Entry("Time", "i-clock", "Remind me", "remind me in {20} minutes to drink water",
          "{۲۰} دقیقه دیگه یادم بنداز آب بخورم"),
    Entry("Notes", "i-note", "Write a note", "note {text}", "یادداشت کن {متن}"),
    Entry("Notes", "i-note", "Read my notes", "read my notes", "یادداشت‌هام رو بخون"),
    Entry("Screen", "i-screen", "Take a screenshot", "take a screenshot", "اسکرین شات بگیر"),
    Entry("Screen", "i-screen", "Explain the screen", "what is on my screen",
          "روی صفحه چی می‌بینی"),
    Entry("System", "i-lock", "Lock the screen", "lock the screen", "صفحه رو قفل کن"),
    Entry("System", "i-power", "Shut down", "shut down the computer", "کامپیوتر رو خاموش کن"),
    Entry("Files", "i-folder", "Find a file", "find the file {name}", "فایل {اسم} رو پیدا کن"),
)  # fmt: skip


def entries() -> list[dict[str, str]]:
    return [asdict(entry) for entry in ENTRIES]
