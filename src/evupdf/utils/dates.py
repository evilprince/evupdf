"""PDF metadata date normalization.

PDF dates look like ``D:YYYYMMDDHHmmSSOHH'mm'``. A value that does not match
that shape is returned unchanged. Missing timezone information is left missing
rather than assumed to be UTC.
"""

from __future__ import annotations

import re
from datetime import date

_PDF_DATE = re.compile(
    r"(?P<year>\d{4})"
    r"(?P<month>\d{2})?"
    r"(?P<day>\d{2})?"
    r"(?P<hour>\d{2})?"
    r"(?P<minute>\d{2})?"
    r"(?P<second>\d{2})?"
    r"(?P<tz>Z|[+-]\d{2}'?\d{2}'?|[+-]\d{2})?"
)


def normalize_pdf_date(value: str | None) -> str | None:
    """Convert a PDF date string to ISO 8601 when the value is unambiguous."""

    if value is None:
        return None
    raw = value.strip()
    if not raw:
        return None

    body = raw[2:] if raw.startswith("D:") else raw
    match = _PDF_DATE.fullmatch(body)
    if match is None:
        return raw

    year = int(match.group("year"))
    month_text = match.group("month")
    day_text = match.group("day")
    if month_text is None or day_text is None:
        return raw

    try:
        parsed = date(year, int(month_text), int(day_text))
    except ValueError:
        return raw

    hour_text = match.group("hour")
    minute_text = match.group("minute")
    second_text = match.group("second")
    if hour_text is None and minute_text is None and second_text is None:
        timezone = match.group("tz")
        if timezone is not None:
            return raw
        return parsed.isoformat()
    if hour_text is None or minute_text is None or second_text is None:
        return raw

    hour = int(hour_text)
    minute = int(minute_text)
    second = int(second_text)
    if hour > 23 or minute > 59 or second > 59:
        return raw

    timezone = _format_timezone(match.group("tz"))
    if match.group("tz") is not None and timezone is None:
        return raw

    stamp = f"{parsed.isoformat()}T{hour:02d}:{minute:02d}:{second:02d}"
    if timezone is None:
        return stamp
    return f"{stamp}{timezone}"


def _format_timezone(value: str | None) -> str | None:
    if value is None:
        return None
    if value == "Z":
        return "+00:00"
    digits = value.replace("'", "")
    sign = digits[0]
    if sign not in "+-":
        return None
    numbers = digits[1:]
    if len(numbers) == 2:
        hours = int(numbers)
        minutes = 0
    elif len(numbers) == 4:
        hours = int(numbers[:2])
        minutes = int(numbers[2:])
    else:
        return None
    if hours > 23 or minutes > 59:
        return None
    return f"{sign}{hours:02d}:{minutes:02d}"
