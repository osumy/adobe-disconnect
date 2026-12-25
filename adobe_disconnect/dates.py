"""Jalali dates used in LMS pages, episode filenames and upload descriptions."""

import re
from datetime import datetime

from persiantools.jdatetime import JalaliDate, JalaliDateTime

MONTHS = "فروردین اردیبهشت خرداد تیر مرداد شهریور مهر آبان آذر دی بهمن اسفند".split()
STAMP = re.compile(
    r"(?P<day>\d{1,2})\s+(?P<month>" + "|".join(MONTHS) + r")\s+(?P<year>\d{4})"
    r"\s*[,،]?\s*(?P<hour>\d{1,2}):(?P<minute>\d{2})\s*(?P<period>صبح|عصر|ظهر|شب)"
)


def extract_persian_date(text: str) -> str:
    for item in re.findall(r"\(([^()]*)\)", text):
        if STAMP.search(item):
            return item.strip()
    raise ValueError("No recording date found")


def parse_persian_datetime(text: str) -> datetime:
    match = STAMP.search(text)
    if not match or not 1 <= int(match["hour"]) <= 12:
        raise ValueError("Invalid LMS timestamp")
    hour = int(match["hour"]) % 12 + (0 if match["period"] == "صبح" else 12)
    return JalaliDateTime(
        int(match["year"]),
        MONTHS.index(match["month"]) + 1,
        int(match["day"]),
        hour,
        int(match["minute"]),
    ).to_gregorian()


def parse_persian_date(text: str) -> JalaliDate:
    """Accept YYYY-MM-DD or DD/MM/YY[YY], including Persian digits."""
    if "/" in text:
        day, month, year = map(int, text.split("/"))
        if year < 100:
            year += 1400
    else:
        year, month, day = map(int, text.split("-"))
    return JalaliDate(year, month, day)


def persian_date_to_text(date: JalaliDate) -> str:
    return f"{date.day} {MONTHS[date.month - 1]} {date.year}"
