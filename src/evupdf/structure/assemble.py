"""Combine layout pairs and page tables into one structured object."""

from __future__ import annotations

from evupdf.models.page import Page
from evupdf.models.structured import StructuredData
from evupdf.structure.fields import add_field


def build_structured_data(
    pages: list[Page],
    pairs: list[tuple[str, str | None]],
) -> StructuredData:
    """Collect key-value fields and one array per table.

    Pairs come from the layout pass. Table rows are copied from each page.
    Text that belongs to a table is not repeated in ``fields``.
    """

    fields: dict[str, str | None] = {}
    for key, value in pairs:
        add_field(fields, key, value)
    tables = [[dict(row) for row in table.rows] for page in pages for table in page.tables]
    return StructuredData(fields=fields, tables=tables)
