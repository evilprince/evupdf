"""Read one DAT Ersatzteile row from a printed calculation line.

A row is kept only when it is inside the Ersatzteile section and names a
part. Labor, paint, and Nebenkosten lines are left alone. Prices use a dot
decimal separator. A missing ETN or price stays null.
"""

from __future__ import annotations

import re

_PRICE = r"\d{1,3}(?:\.\d{3})*,\d{2}"
_ETN = r"[A-Z0-9]*\d[A-Z0-9]{3,}"
_PART = re.compile(
    rf"^(?P<dvn>\d{{5}})\s+E"
    rf"(?:\((?P<paren>{_ETN})\)?|\s+(?P<bare>{_ETN}))?"
    rf"\s+(?P<desc>.+?)"
    rf"(?:\s+(?P<qty>\d+)(?:\s+(?P<unit>{_PRICE})\s+(?P<total>{_PRICE}))?)?"
    rf"\s*$",
    re.IGNORECASE,
)
_STOP = ("nebenkosten", "arbeitslohn", "lackierung", "endsummenkalkulation")


def parse_dat_part(line: str) -> dict[str, str | None] | None:
    """Parse one Ersatzteile line. Return null when the line is not a part."""

    text = " ".join(line.split())
    match = _PART.fullmatch(text)
    if match is None:
        return None
    description = " ".join(match.group("desc").split())
    if not description:
        return None
    etn = match.group("paren") or match.group("bare")
    return {
        "dvn": match.group("dvn"),
        "etn": etn,
        "description": description,
        "quantity": match.group("qty"),
        "unit_price": _dot(match.group("unit")),
        "line_total": _dot(match.group("total")),
    }


def iter_dat_parts(page_text: str) -> list[dict[str, str | None]]:
    """Return Ersatzteile rows from ``page_text``, one part per printed line."""

    found: list[dict[str, str | None]] = []
    active = False
    for raw in page_text.splitlines():
        line = " ".join(raw.split())
        if not line:
            continue
        label = _label(line)
        if label.startswith("ersatzteile"):
            active = True
            continue
        if active and any(label.startswith(token) for token in _STOP):
            active = False
            continue
        if not active:
            continue
        parsed = parse_dat_part(line)
        if parsed is not None:
            found.append(parsed)
    return found


def _dot(value: str | None) -> str | None:
    if value is None:
        return None
    if "," in value:
        return value.replace(".", "").replace(",", ".")
    return value


def _label(value: str) -> str:
    return " ".join(re.sub(r"[^a-z0-9]+", " ", value.lower()).split())
