"""Find ``Label: Value`` lines in extracted text."""

from __future__ import annotations

import re

# The key stops at the first colon. A leading letter avoids matching times
# such as "10:30" and bare numbers.
_KEY_VALUE = re.compile(r"^(?P<key>[A-Za-z][A-Za-z0-9 .'/&()#_+-]{0,80}?)\s*[:：]\s*(?P<value>.*)$")
_URL_KEYS = {"http", "https"}


def parse_key_values(text: str) -> list[tuple[str, str | None]]:
    """Return label/value pairs from lines that contain a colon.

    The value is ``None`` when the label is present and the value side is
    blank. Lines that do not match are ignored.
    """

    pairs: list[tuple[str, str | None]] = []
    for line in text.splitlines():
        match = _KEY_VALUE.match(line.strip())
        if match is None:
            continue
        key = " ".join(match.group("key").split())
        if not key or key.lower() in _URL_KEYS:
            continue
        value = " ".join(match.group("value").split())
        pairs.append((key, value or None))
    return pairs


def add_field(fields: dict[str, str | None], key: str, value: str | None) -> None:
    """Insert a pair without dropping a different value for the same label."""

    if key not in fields:
        fields[key] = value
        return
    if fields[key] == value:
        return
    suffix = 2
    while f"{key} ({suffix})" in fields:
        suffix += 1
    fields[f"{key} ({suffix})"] = value
