"""Classify extracted auto-parts documents from printed labels.

Matching uses a fixed vocabulary and value patterns. It does not call a
language model and it does not invent a part number, price, or quantity.
"""

from __future__ import annotations

import re
from typing import Literal

from evupdf.models.parts import PartLine, PartsDocument
from evupdf.models.structured import StructuredData
from evupdf.structure.datparts import iter_dat_parts

_COLUMN_ALIASES = {
    "part no": "part_number",
    "part number": "part_number",
    "p n": "part_number",
    "pn": "part_number",
    "item code": "part_number",
    "article": "part_number",
    "article no": "part_number",
    "article number": "part_number",
    "sku": "part_number",
    "leit nr": "part_number",
    "dvn": "part_number",
    "material code": "part_number",
    "material no": "part_number",
    "spare part no": "part_number",
    "spare part number": "part_number",
    "oem": "oem_number",
    "oem no": "oem_number",
    "oem number": "oem_number",
    "oe no": "oem_number",
    "oe number": "oem_number",
    "teile nr": "oem_number",
    "teilenummer": "oem_number",
    "etn": "oem_number",
    "description": "description",
    "bezeichnung": "description",
    "item name": "description",
    "part name": "description",
    "product": "description",
    "product name": "description",
    "particulars": "description",
    "item description": "description",
    "desc": "description",
    "brand": "brand",
    "make": "brand",
    "manufacturer": "brand",
    "mfr": "brand",
    "mfg": "brand",
    "qty": "quantity",
    "quantity": "quantity",
    "qnty": "quantity",
    "nos": "quantity",
    "pcs": "quantity",
    "mrp": "unit_price",
    "rate": "unit_price",
    "unit price": "unit_price",
    "price": "unit_price",
    "unit rate": "unit_price",
    "list price": "unit_price",
    "basic rate": "unit_price",
    "preis": "unit_price",
    "amount": "line_total",
    "line total": "line_total",
    "total amount": "line_total",
    "net amount": "line_total",
    "value": "line_total",
    "discount": "discount",
    "disc": "discount",
    "tax": "tax",
    "gst": "tax",
    "vat": "tax",
    "hsn": "hsn",
    "hsn code": "hsn",
    "hsn sac": "hsn",
    "sac": "hsn",
    "fitment": "fitment",
    "vehicle": "fitment",
    "model": "fitment",
    "application": "fitment",
    "suitable for": "fitment",
    "year": "fitment",
}

_HEADER_ALIASES = {
    "invoice number": "invoice_number",
    "invoice no": "invoice_number",
    "bill no": "invoice_number",
    "bill number": "invoice_number",
    "inv no": "invoice_number",
    "invoice date": "invoice_date",
    "bill date": "invoice_date",
    "date": "invoice_date",
    "po number": "po_number",
    "po no": "po_number",
    "order no": "po_number",
    "order number": "po_number",
    "gstin": "gstin",
    "gst no": "gstin",
    "customer": "customer",
    "buyer": "customer",
    "bill to": "customer",
    "supplier": "supplier",
    "vendor": "supplier",
    "seller": "supplier",
    "grand total": "grand_total",
    "net total": "grand_total",
    "invoice total": "grand_total",
}

_IDENTITY = {"part_number", "oem_number", "description", "hsn"}
_NUMERIC = {"quantity", "unit_price", "line_total", "discount", "tax"}
_QUANTITY = re.compile(
    r"^(?:qty\s*)?(\d[\d,]*(?:\.\d+)?)(?:\s*(?:nos|pcs|pc|pieces))?$",
    re.IGNORECASE,
)
_MONEY = re.compile(
    r"^(?:(?:rs\.?|inr|usd|eur|₹|\$|€|£)\s*)?(\d[\d,]*(?:\.\d+)?)(?:\s*(?:rs\.?|inr|%))?$",
    re.IGNORECASE,
)


def classify_parts(data: StructuredData, page_text: str = "") -> PartsDocument:
    """Map extracted fields, tables, and parts lists onto auto-parts records."""

    lines = [line for table in data.tables for line in _lines_from_table(table)]
    lines.extend(_new_lines(_lines_from_parts_list(page_text), lines))
    lines.extend(_new_lines(_lines_from_dat(page_text), lines))
    header, unmapped, lone = _header_fields(data.fields)
    if not lines and _has_identity(lone):
        lines.append(_line_from_values(lone))
    return PartsDocument(
        document_type=_document_type(lines),
        header=header,
        lines=lines,
        unmapped=unmapped,
    )


def normalize_label(label: str) -> str:
    """Lowercase a header and drop punctuation so aliases can match."""

    text = label.lower().replace("#", " no ").replace("&", " and ")
    text = re.sub(r"[^a-z0-9]+", " ", text)
    return " ".join(text.split())


_PART_CODE = re.compile(r"^(?:KN|\d{4})$")
_TRAILING_PRICE = re.compile(r"\s(?P<price>\d+\.\d{2})(?P<star>\*)?\s*$")


def _lines_from_dat(page_text: str) -> list[PartLine]:
    lines: list[PartLine] = []
    for item in iter_dat_parts(page_text):
        quantity = item["quantity"]
        unit_price = item["unit_price"]
        line_total = item["line_total"]
        lines.append(
            PartLine(
                part_number=item["dvn"],
                oem_number=item["etn"],
                description=item["description"],
                quantity=_parse_number("quantity", quantity) if quantity else None,
                unit_price=_parse_number("unit_price", unit_price) if unit_price else None,
                line_total=_parse_number("line_total", line_total) if line_total else None,
            )
        )
    return lines


def _lines_from_parts_list(page_text: str) -> list[PartLine]:
    """Read a LEIT-NR / BEZEICHNUNG / TEILE-NR / PREIS list from page text."""

    lines: list[PartLine] = []
    columns: tuple[int, int, int] | None = None
    for raw_line in page_text.splitlines():
        if _is_parts_header(raw_line):
            columns = _parts_columns(raw_line)
            continue
        if columns is None:
            continue
        parsed = _parse_parts_row(raw_line, columns)
        if parsed is None:
            columns = None
            continue
        lines.append(parsed)
    return lines


def _is_parts_header(line: str) -> bool:
    label = normalize_label(line)
    return all(token in label for token in ("leit nr", "bezeichnung", "teile nr", "preis"))


def _parts_columns(header: str) -> tuple[int, int, int] | None:
    description = header.find("BEZEICHNUNG")
    oem = header.find("TEILE-NR")
    price = header.find("PREIS")
    if description < 0 or oem <= description or price <= oem:
        return None
    return description, oem, price


def _parse_parts_row(line: str, columns: tuple[int, int, int]) -> PartLine | None:
    description_at, oem_at, _price_at = columns
    part_number = line[:description_at].strip()
    if _PART_CODE.fullmatch(part_number) is None:
        return None
    description = line[description_at:oem_at].strip()
    tail = line[oem_at:]
    priced = _TRAILING_PRICE.search(tail)
    price_text: str | None = None
    starred = False
    if priced is not None:
        price_text = priced.group("price")
        starred = priced.group("star") is not None
        tail = tail[: priced.start()]
    oem_number = tail.strip() or None
    if not description and oem_number is None and price_text is None:
        return None
    extra: dict[str, str | None] = {}
    if starred and price_text is not None:
        extra["PREIS"] = f"{price_text}*"
    return _part_line(
        {
            "part_number": part_number,
            "oem_number": oem_number,
            "description": description or None,
            "unit_price": _parse_number("unit_price", price_text) if price_text else None,
        },
        extra,
    )


def _new_lines(candidates: list[PartLine], existing: list[PartLine]) -> list[PartLine]:
    seen = {(line.part_number, line.oem_number, line.description) for line in existing}
    added: list[PartLine] = []
    for line in candidates:
        key = (line.part_number, line.oem_number, line.description)
        if key in seen:
            continue
        seen.add(key)
        added.append(line)
    return added


def _lines_from_table(rows: list[dict[str, str | None]]) -> list[PartLine]:
    if not rows:
        return []
    mapping: dict[str, str | None] = {}
    used: set[str] = set()
    for key in rows[0]:
        canonical = _COLUMN_ALIASES.get(_without_currency(normalize_label(key)))
        if canonical is not None and canonical not in used:
            mapping[key] = canonical
            used.add(canonical)
        else:
            mapping[key] = None
    if not used.intersection(_IDENTITY):
        return []

    lines: list[PartLine] = []
    for row in rows:
        values: dict[str, str | int | float | None] = {}
        extra: dict[str, str | None] = {}
        for key, raw in row.items():
            canonical = mapping[key]
            if canonical is None:
                if raw is not None:
                    extra[key] = raw
                continue
            parsed = _parse(canonical, raw)
            if parsed is None and raw:
                extra[key] = raw
                continue
            values[canonical] = parsed
        if not any(value is not None for value in values.values()) and not extra:
            continue
        lines.append(_part_line(values, extra))
    return lines


def _header_fields(
    fields: dict[str, str | None],
) -> tuple[dict[str, str | None], dict[str, str | None], dict[str, str | int | float | None]]:
    header: dict[str, str | None] = {}
    unmapped: dict[str, str | None] = {}
    lone: dict[str, str | int | float | None] = {}
    for key, raw in fields.items():
        normalized = _without_currency(normalize_label(key))
        if normalized in _HEADER_ALIASES:
            canonical = _HEADER_ALIASES[normalized]
            if canonical in header:
                unmapped[key] = raw
            else:
                header[canonical] = raw
            continue
        column = _COLUMN_ALIASES.get(normalized)
        if column is not None and column not in lone:
            parsed = _parse(column, raw)
            if parsed is None and raw:
                unmapped[key] = raw
            else:
                lone[column] = parsed
            continue
        unmapped[key] = raw
    return header, unmapped, lone


def _line_from_values(values: dict[str, str | int | float | None]) -> PartLine:
    return _part_line(values, {})


def _part_line(
    values: dict[str, str | int | float | None],
    extra: dict[str, str | None],
) -> PartLine:
    return PartLine(
        part_number=_as_text(values.get("part_number")),
        oem_number=_as_text(values.get("oem_number")),
        description=_as_text(values.get("description")),
        brand=_as_text(values.get("brand")),
        quantity=_as_number(values.get("quantity")),
        unit_price=_as_number(values.get("unit_price")),
        line_total=_as_number(values.get("line_total")),
        discount=_as_number(values.get("discount")),
        tax=_as_number(values.get("tax")),
        hsn=_as_text(values.get("hsn")),
        fitment=_as_text(values.get("fitment")),
        extra=extra,
    )


def _as_text(value: str | int | float | None) -> str | None:
    if isinstance(value, str):
        return value
    return None


def _as_number(value: str | int | float | None) -> float | None:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    return float(value)


def _document_type(
    lines: list[PartLine],
) -> Literal["parts_invoice", "parts_list", "unknown"]:
    if not lines:
        return "unknown"
    if any(line.unit_price is not None or line.line_total is not None for line in lines):
        return "parts_invoice"
    return "parts_list"


def _has_identity(values: dict[str, str | int | float | None]) -> bool:
    return any(values.get(name) not in (None, "") for name in _IDENTITY)


def _parse(canonical: str, raw: str | None) -> str | int | float | None:
    if raw is None:
        return None
    text = " ".join(raw.split())
    if not text:
        return None
    if canonical in _NUMERIC:
        return _parse_number(canonical, text)
    return text


def _parse_number(canonical: str, text: str) -> int | float | None:
    pattern = _QUANTITY if canonical == "quantity" else _MONEY
    match = pattern.fullmatch(text.strip())
    if match is None:
        return None
    number = float(match.group(1).replace(",", ""))
    if number.is_integer():
        return int(number)
    return number


def _without_currency(label: str) -> str:
    trimmed = re.sub(r"\b(rs|inr|usd|eur)\b", " ", label)
    return " ".join(trimmed.split())
