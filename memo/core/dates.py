"""Days and times as people say them."""

import re
from datetime import date, datetime, timedelta

MONTHS = ("january", "february", "march", "april", "may", "june", "july", "august",
          "september", "october", "november", "december")
# Python's numbering: Monday is 0.
_WEEKDAYS = ("monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday")
_PARTS = (  # (pattern, usual hour, after noon)
    (r"afternoon", 15, True),
    (r"morning", 9, False),
    (r"noon", 12, False),
    (r"evening", 17, True),
    (r"tonight|night", 21, True),
)


def spoken_date(day: date) -> str:
    """"Saturday 2 January 2027"."""
    weekday, month = _WEEKDAYS[day.weekday()], MONTHS[day.month - 1]
    return f"{weekday.title()} {day.day} {month.title()} {day.year}"


def _find(pattern: str, text: str) -> re.Match[str] | None:
    return re.search(rf"(?<!\w)(?:{pattern})(?!\w)", text)


def _day(text: str, today: date) -> date | None:
    if found := _find(r"(\d{4})-(\d\d?)-(\d\d?)", text):
        return date(*map(int, found.groups()))
    months = "|".join(MONTHS)
    if found := _find(rf"(\d\d?)(?:st|nd|rd|th)?(?: of)? ({months})(?: (\d{{4}}))?", text):
        number, name, year = found.groups()
        month = MONTHS.index(name) + 1
        if year:
            return date(int(year), month, int(number))
        chosen = date(today.year, month, int(number))
        return chosen if chosen >= today else date(today.year + 1, month, int(number))
    if _find(r"day after tomorrow", text):
        return today + timedelta(days=2)
    if _find(r"tomorrow", text):
        return today + timedelta(days=1)
    if found := _find(r"in (\d{1,3}) (day|week)s?", text):
        size = 7 if found[2] == "week" else 1
        return today + timedelta(days=int(found[1]) * size)
    for weekday, name in enumerate(_WEEKDAYS):
        if _find(name, text):
            return today + timedelta(days=(weekday - today.weekday() - 1) % 7 + 1)
    if _find(r"next week", text):
        return today + timedelta(days=7)
    if _find(r"today|tonight", text):
        return today
    return None


def _time(text: str) -> tuple[int, int] | None:
    part = next(((hour, late) for p, hour, late in _PARTS if _find(p, text)), None)
    found = (_find(r"at (\d\d?)(?::(\d\d))?(?: ?(?:am|pm))?", text)
             or _find(r"(\d\d?):(\d\d)", text))
    if not found:
        return (part[0], 0) if part else None
    hour, minute = int(found[1]), int(found[2] or 0)
    if hour > 23 or minute > 59:
        return None
    am, pm = _find(r"\d ?am", text), _find(r"\d ?pm", text)
    if pm or (part and part[1]):
        hour += 12 if hour < 12 else 0
    elif not part and not am and 1 <= hour < 7:
        hour += 12  # "at 5" is five in the afternoon
    return hour, minute


def parse(text: str, now: datetime) -> datetime | None:
    """The moment a phrase such as "tomorrow evening" or "next week" names, else None.

    A day without a time means nine in the morning.
    """
    text = text.lower()
    try:
        day, time = _day(text, now.date()), _time(text)
    except (ValueError, OverflowError):
        return None
    if day is None and time is None:
        return None
    hour, minute = time or (9, 0)
    found = datetime.combine(day or now.date(), datetime.min.time()).replace(
        hour=hour, minute=minute)
    if day is None and found <= now:
        found += timedelta(days=1)
    return found
