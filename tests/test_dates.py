from datetime import datetime

import pytest

from adobe_disconnect.dates import (
    extract_persian_date,
    parse_persian_date,
    parse_persian_datetime,
    persian_date_to_text,
)


@pytest.mark.parametrize(
    "text,hour",
    [
        ("۱۶ فروردین ۱۴۰۵، ۱:۳۶ عصر", 13),
        ("یکشنبه، 16 فروردین 1405, 12:36 صبح", 0),
        ("16 فروردین 1405، 12:36 ظهر", 12),
    ],
)
def test_lms_timestamp(text, hour):
    stamp = extract_persian_date(f"کلاس (سرور) ({text})")
    assert parse_persian_datetime(stamp) == datetime(2026, 4, 5, hour, 36)


def test_date_formats():
    assert parse_persian_date("۱۴۰۵-۰۱-۱۶") == parse_persian_date("16/01/05")
    assert persian_date_to_text(parse_persian_date("16/1/1405")) == "16 فروردین 1405"
    with pytest.raises(ValueError):
        parse_persian_datetime("bad input")
