"""Persian (Jalali) dates, and days and times as people say them."""

import re
from datetime import date, datetime, timedelta

from memo.core.text import normalize

MONTHS = ("فروردین", "اردیبهشت", "خرداد", "تیر", "مرداد", "شهریور",
          "مهر", "آبان", "آذر", "دی", "بهمن", "اسفند")
# Python's numbering: Monday is 0. Longer names first, as they all end in «شنبه».
_WEEKDAYS = (
    (r"یک ?شنبه|sunday", 6), (r"دو ?شنبه|monday", 0), (r"سه ?شنبه|tuesday", 1),
    (r"چهار ?شنبه|wednesday", 2), (r"پنج ?شنبه|thursday", 3), (r"جمعه|friday", 4),
    (r"شنبه|saturday", 5),
)
_DAY_NAMES = ("دوشنبه", "سه‌شنبه", "چهارشنبه", "پنجشنبه", "جمعه", "شنبه", "یکشنبه")
# Patterns are matched against normalized text, where «آ» is written «ا».
_PARTS = (  # (pattern, usual hour, after noon)
    (r"بعد ?از ?ظهر|afternoon", 15, True),
    (r"صبح|morning", 9, False),
    (r"ظهر|noon", 12, False),
    (r"عصر|evening", 17, True),
    (r"غروب", 18, True),
    (r"امشب|شب|tonight|night", 21, True),
)


def to_jalali(day: date) -> tuple[int, int, int]:
    before = (0, 31, 59, 90, 120, 151, 181, 212, 243, 273, 304, 334)
    leap_year = day.year + 1 if day.month > 2 else day.year
    days = (355666 + 365 * day.year + (leap_year + 3) // 4 - (leap_year + 99) // 100
            + (leap_year + 399) // 400 + day.day + before[day.month - 1])
    year = -1595 + 33 * (days // 12053)
    days %= 12053
    year += 4 * (days // 1461)
    days %= 1461
    if days > 365:
        year += (days - 1) // 365
        days = (days - 1) % 365
    if days < 186:
        return year, 1 + days // 31, 1 + days % 31
    return year, 7 + (days - 186) // 30, 1 + (days - 186) % 30


def from_jalali(year: int, month: int, day: int) -> date:
    """Raise ValueError for a date the calendar does not have."""
    if not (1 <= month <= 12 and 1 <= day <= (31 if month <= 6 else 30)):
        raise ValueError("no such date")
    shifted = year + 1595
    days = (-355668 + 365 * shifted + shifted // 33 * 8 + (shifted % 33 + 3) // 4 + day
            + ((month - 1) * 31 if month < 7 else (month - 7) * 30 + 186))
    found = date(1, 1, 1) + timedelta(days=days - 366)  # days counts from 1 January of year 0
    if to_jalali(found) != (year, month, day):
        raise ValueError("no such date")
    return found


def spoken_date(day: date) -> str:
    """«شنبه ۱۲ دی ۱۴۰۵» (with western digits)."""
    year, month, number = to_jalali(day)
    return f"{_DAY_NAMES[day.weekday()]} {number} {MONTHS[month - 1]} {year}"


def _find(pattern: str, text: str) -> re.Match[str] | None:
    return re.search(rf"(?<!\w)(?:{pattern})(?!\w)", text)


def _day(text: str, today: date) -> date | None:
    if found := _find(r"(\d{4})-(\d\d?)-(\d\d?)", text):
        return date(*map(int, found.groups()))
    if found := _find(r"(1[34]\d\d)/(\d\d?)/(\d\d?)", text):
        return from_jalali(*map(int, found.groups()))
    months = "|".join(normalize(name) for name in MONTHS)
    if found := _find(rf"(\d\d?) ?(?:ام |م )?({months})(?: ماه)?(?: (1[34]\d\d))?", text):
        number, name, year = found.groups()
        month = [normalize(one) for one in MONTHS].index(name) + 1
        if year:
            return from_jalali(int(year), month, int(number))
        now = to_jalali(today)[0]
        chosen = from_jalali(now, month, int(number))
        return chosen if chosen >= today else from_jalali(now + 1, month, int(number))
    if _find(r"پس ?فردا|day after tomorrow", text):
        return today + timedelta(days=2)
    if _find(r"فردا|tomorrow", text):
        return today + timedelta(days=1)
    if found := (_find(r"(\d{1,3}) (روز|هفته) (?:دیگه|دیگر|بعد)", text)
                 or _find(r"in (\d{1,3}) (day|week)s?", text)):
        size = 7 if found[2] in ("هفته", "week") else 1
        return today + timedelta(days=int(found[1]) * size)
    for pattern, weekday in _WEEKDAYS:
        if _find(pattern, text):
            return today + timedelta(days=(weekday - today.weekday() - 1) % 7 + 1)
    if _find(r"هفته (?:بعد|دیگه|دیگر|اینده)|next week", text):
        return today + timedelta(days=7)
    if _find(r"امروز|امشب|today|tonight", text):
        return today
    return None


def _time(text: str) -> tuple[int, int] | None:
    part = next(((hour, late) for p, hour, late in _PARTS if _find(p, text)), None)
    found = (_find(r"ساعت (\d\d?)(?::(\d\d))?( و نیم)?", text)
             or _find(r"at (\d\d?)(?::(\d\d))?()(?: ?(?:am|pm))?", text)
             or _find(r"(\d\d?):(\d\d)()", text))
    if not found:
        return (part[0], 0) if part else None
    hour, minute = int(found[1]), int(found[2] or 0) or (30 if found[3] else 0)
    if hour > 23 or minute > 59:
        return None
    english_am, english_pm = _find(r"\d ?am", text), _find(r"\d ?pm", text)
    if english_pm or (part and part[1]):
        hour += 12 if hour < 12 else 0
    elif not part and not english_am and 1 <= hour < 7:
        hour += 12  # «ساعت ۵» is five in the afternoon
    return hour, minute


def parse(text: str, now: datetime) -> datetime | None:
    """The moment a phrase such as «پس‌فردا عصر» or «شنبه بعد» names, else None.

    A day without a time means nine in the morning.
    """
    text = normalize(text)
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
