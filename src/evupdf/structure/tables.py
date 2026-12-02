"""Normalize a detected table grid into an array of row objects."""

from __future__ import annotations

from typing import Any

from evupdf.models.table import ExtractedTable


def table_from_grid(
    *,
    table_id: str,
    page_number: int,
    bbox: tuple[float, float, float, float] | None,
    columns: list[str],
    grid: list[list[Any]],
    header_in_grid: bool,
) -> ExtractedTable | None:
    """Build a table from a rectangular grid of cell text.

    When ``header_in_grid`` is true, the first row is the header and is not
    repeated in ``rows``. A grid with no body rows is omitted.
    """

    if not grid and not columns:
        return None
    width = max([len(row) for row in grid], default=len(columns))
    if width == 0:
        return None
    header = _columns(columns, width)
    body = grid[1:] if header_in_grid and grid else grid
    if not body:
        return None
    rows = [_row_object(header, row) for row in body]
    return ExtractedTable(
        table_id=table_id,
        page_number=page_number,
        bbox=bbox,
        columns=header,
        rows=rows,
    )


def _columns(names: list[str], width: int) -> list[str]:
    columns: list[str] = []
    used: set[str] = set()
    for index in range(width):
        raw = _cell(names[index]) if index < len(names) else None
        label = raw or f"column_{index + 1}"
        candidate = label
        suffix = 2
        while candidate in used:
            candidate = f"{label} ({suffix})"
            suffix += 1
        used.add(candidate)
        columns.append(candidate)
    return columns


def _row_object(columns: list[str], row: list[Any]) -> dict[str, str | None]:
    values = [_cell(cell) for cell in row]
    if len(values) < len(columns):
        values.extend([None] * (len(columns) - len(values)))
    return dict(zip(columns, values[: len(columns)], strict=False))


def _cell(value: Any) -> str | None:
    if value is None:
        return None
    text = " ".join(str(value).split())
    return text or None
