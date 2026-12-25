import re
from datetime import datetime, timezone
from persiantools.jdatetime import JalaliDateTime

persian_months = {
    "فروردین": 1, "اردیبهشت": 2, "خرداد": 3,
    "تیر": 4, "مرداد": 5, "شهریور": 6,
    "مهر": 7, "آبان": 8, "آذر": 9,
    "دی": 10, "بهمن": 11, "اسفند": 12,
}

def extract_persian_date(text: str) -> str:
    """Extract the Persian date string from a recording list <li> text."""
    months_pattern = "|".join(persian_months.keys())
    re_pattern = rf"\(\s*[^)]*(\d{{1,2}})\s+({months_pattern})\s+(\d{{4}})[^)]*\d{{1,2}}:\d{{2}}\s+(صبح|عصر|ظهر)\s*\)"
    match = re.search(re_pattern, text)
    if not match:
        raise ValueError("No date match found")
    # Return the whole matched date/time part without the outer parentheses
    return match.group(0)[1:-1]

def parse_persian_datetime(date_str: str) -> datetime:
    """
    Convert a Persian date/time string like 
    'یکشنبه، 16 فروردین 1405، 1:36 عصر' or '16 فروردین 1405، 1:36 عصر'
    to a Gregorian datetime.
    """
    # Replace all Arabic commas (U+060C) with ASCII commas
    date_str = date_str.replace('\u060C', ',')
    # Also replace any Arabic semicolons or other artifacts if present
    date_str = date_str.strip()

    # Remove the weekday prefix if it exists (e.g. 'یکشنبه، ')
    if '،' in date_str or ',' in date_str:
        # Split by first comma
        first_comma = date_str.index(',') if ',' in date_str else date_str.index('،')
        prefix = date_str[:first_comma].strip()
        # Check if prefix is a Persian weekday (contains Persian letters)
        if any('\u0600' <= c <= '\u06ff' for c in prefix):
            date_str = date_str[first_comma+1:].strip()
    # Now the string should be like "16 فروردین 1405، 1:36 عصر"
    date_str = date_str.replace('،', ',')  # ensure all are ASCII
    parts = date_str.split(',')
    if len(parts) < 2:
        raise ValueError("Invalid format: missing time")
    date_part = parts[0].strip()   # "16 فروردین 1405"
    time_part = parts[1].strip()   # "1:36 عصر"

    # Parse date
    date_parts = date_part.split()
    if len(date_parts) < 3:
        raise ValueError(f"Invalid date part: {date_part}")
    day_str, month_name, year_str = date_parts[0], date_parts[1], date_parts[2]
    day = int(day_str)
    month = persian_months[month_name]
    year = int(year_str)

    # Parse time
    time_parts = time_part.split()
    if len(time_parts) < 2:
        raise ValueError(f"Invalid time part: {time_part}")
    time_str, am_pm = time_parts[0], time_parts[1]
    hour, minute = map(int, time_str.split(':'))
    if am_pm == "عصر" and hour < 12:
        hour += 12
    elif am_pm == "صبح" and hour == 12:
        hour = 0

    # Create JalaliDateTime (no timezone argument)
    jdt = JalaliDateTime(year, month, day, hour, minute, 0, 0)
    # Convert to Gregorian
    return jdt.to_gregorian()
