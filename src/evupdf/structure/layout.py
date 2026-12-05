"""Structure a page from word positions.

No schema, dictionary, or language model is used. A label is the text on the
left of a wide gap. A table is either ruled, or a repeated row of three or
more aligned columns. A two-column run becomes a table only when the first
row is a heading and the rows under it are numbers.
"""

from __future__ import annotations

import re
from typing import NamedTuple

from evupdf.models.table import ExtractedTable
from evupdf.structure.datparts import parse_dat_part
from evupdf.structure.fields import parse_key_values
from evupdf.structure.tables import table_from_grid

# A normal space between words is about 3 points. A column gutter is wider.
_COLUMN_GAP = 14.0
_ROW_GAP = 36.0
_ALIGN = 10.0
_NUMBER = re.compile(r"^[₹$€£]?\s*-?\d[\d,]*(?:\.\d+)?%?$")


class Word(NamedTuple):
    """One word and its box, in PDF points."""

    x0: float
    y0: float
    x1: float
    y1: float
    text: str


class _Segment(NamedTuple):
    text: str
    bbox: tuple[float, float, float, float]


class _Row(NamedTuple):
    segments: tuple[_Segment, ...]

    @property
    def top(self) -> float:
        return min(segment.bbox[1] for segment in self.segments)

    @property
    def bottom(self) -> float:
        return max(segment.bbox[3] for segment in self.segments)


def analyze_layout(
    words: list[Word],
    *,
    page_number: int,
    excluded_bboxes: list[tuple[float, float, float, float]],
    preserve_coordinates: bool,
    table_index_start: int,
) -> tuple[list[tuple[str, str | None]], list[ExtractedTable]]:
    """Return key-value pairs and alignment tables for words outside ruled tables."""

    visible = [word for word in words if not _inside_any(word, excluded_bboxes)]
    rows = _rows(visible)
    pairs: list[tuple[str, str | None]] = []
    tables: list[ExtractedTable] = []
    for band in _bands(rows):
        if _is_aligned_table(band):
            table = _table_from_band(
                band,
                page_number=page_number,
                table_index=table_index_start + len(tables),
                preserve_coordinates=preserve_coordinates,
            )
            if table is not None:
                tables.append(table)
                continue
        for row in band:
            pairs.extend(_pairs_from_row(row))
    return pairs, tables


def _rows(words: list[Word]) -> list[_Row]:
    ordered = sorted(words, key=lambda word: ((word.y0 + word.y1) / 2, word.x0))
    lines: list[list[Word]] = []
    for word in ordered:
        if lines and _same_line(word, lines[-1]):
            lines[-1].append(word)
        else:
            lines.append([word])
    return [_row(line) for line in lines if line]


def _same_line(word: Word, line: list[Word]) -> bool:
    midpoint = (word.y0 + word.y1) / 2
    line_mid = sum((item.y0 + item.y1) / 2 for item in line) / len(line)
    height = max(word.y1 - word.y0, 1.0)
    return abs(midpoint - line_mid) <= max(3.0, height * 0.7)


def _row(line: list[Word]) -> _Row:
    ordered = sorted(line, key=lambda word: word.x0)
    groups: list[list[Word]] = [[ordered[0]]]
    for word in ordered[1:]:
        gap = word.x0 - groups[-1][-1].x1
        if gap >= _COLUMN_GAP:
            groups.append([word])
        else:
            groups[-1].append(word)
    return _Row(tuple(_segment(group) for group in groups))


def _segment(group: list[Word]) -> _Segment:
    text = " ".join(word.text for word in group)
    bbox = (
        round(min(word.x0 for word in group), 2),
        round(min(word.y0 for word in group), 2),
        round(max(word.x1 for word in group), 2),
        round(max(word.y1 for word in group), 2),
    )
    return _Segment(" ".join(text.split()), bbox)


def _bands(rows: list[_Row]) -> list[list[_Row]]:
    if not rows:
        return []
    bands: list[list[_Row]] = [[rows[0]]]
    for row in rows[1:]:
        previous = bands[-1][-1]
        gap = row.top - previous.bottom
        if _aligned(previous, row) and gap <= _ROW_GAP:
            bands[-1].append(row)
        else:
            bands.append([row])
    return bands


def _aligned(left: _Row, right: _Row) -> bool:
    if len(left.segments) < 2 or len(left.segments) != len(right.segments):
        return False
    return all(
        abs(first.bbox[0] - second.bbox[0]) <= _ALIGN
        for first, second in zip(left.segments, right.segments, strict=True)
    )


def _is_aligned_table(rows: list[_Row]) -> bool:
    columns = len(rows[0].segments)
    if columns >= 3 and len(rows) >= 2:
        return True
    if columns != 2 or len(rows) < 3:
        return False
    heading = rows[0].segments[1].text
    if _is_number(heading):
        return False
    body = [row.segments[1].text for row in rows[1:]]
    numeric = sum(_is_number(value) for value in body)
    return numeric > 0 and numeric * 2 >= len(body)


def _pairs_from_row(row: _Row) -> list[tuple[str, str | None]]:
    if len(row.segments) == 1:
        return parse_key_values(row.segments[0].text)
    if len(row.segments) != 2:
        return []
    key = row.segments[0].text.strip().rstrip(":：").strip()
    key = " ".join(key.split())
    if not key or len(key) > 80 or len(key.split()) > 8 or key.lower() in {"http", "https"}:
        return []
    value = " ".join(row.segments[1].text.split())
    return [(key, value or None)]


def _table_from_band(
    rows: list[_Row],
    *,
    page_number: int,
    table_index: int,
    preserve_coordinates: bool,
) -> ExtractedTable | None:
    dat_rows = _dat_rows(rows)
    if dat_rows is not None:
        columns = ["dvn", "etn", "description", "quantity", "unit_price", "line_total"]
        grid: list[list[str | None]] = [list(columns)]
        for item in dat_rows:
            grid.append(
                [
                    item["dvn"],
                    item["etn"],
                    item["description"],
                    item["quantity"],
                    item["unit_price"],
                    item["line_total"],
                ]
            )
        boxes = [segment.bbox for row in rows for segment in row.segments]
        bbox = _band_bbox(boxes) if preserve_coordinates else None
        return table_from_grid(
            table_id=f"p{page_number}_t{table_index}",
            page_number=page_number,
            bbox=bbox,
            columns=columns,
            grid=grid,
            header_in_grid=True,
        )
    use_header = _header_row(rows[0])
    columns = [segment.text for segment in rows[0].segments] if use_header else []
    boxes = [segment.bbox for row in rows for segment in row.segments]
    bbox = (
        (
            min(box[0] for box in boxes),
            min(box[1] for box in boxes),
            max(box[2] for box in boxes),
            max(box[3] for box in boxes),
        )
        if preserve_coordinates
        else None
    )
    return table_from_grid(
        table_id=f"p{page_number}_t{table_index}",
        page_number=page_number,
        bbox=bbox,
        columns=columns,
        grid=[[segment.text for segment in row.segments] for row in rows],
        header_in_grid=use_header,
    )


def _dat_rows(rows: list[_Row]) -> list[dict[str, str | None]] | None:
    parsed = [parse_dat_part(" ".join(segment.text for segment in row.segments)) for row in rows]
    if len(parsed) < 2 or any(item is None for item in parsed):
        return None
    return [item for item in parsed if item is not None]


def _band_bbox(
    boxes: list[tuple[float, float, float, float]],
) -> tuple[float, float, float, float]:
    return (
        min(box[0] for box in boxes),
        min(box[1] for box in boxes),
        max(box[2] for box in boxes),
        max(box[3] for box in boxes),
    )


def _header_row(row: _Row) -> bool:
    texts = [segment.text for segment in row.segments]
    if not all(texts):
        return False
    return any(not _is_number(text) for text in texts)


def _is_number(value: str) -> bool:
    return _NUMBER.fullmatch(value.strip()) is not None


def _inside_any(word: Word, boxes: list[tuple[float, float, float, float]]) -> bool:
    center_x = (word.x0 + word.x1) / 2
    center_y = (word.y0 + word.y1) / 2
    for left, top, right, bottom in boxes:
        if left <= center_x <= right and top <= center_y <= bottom:
            return True
    return False
