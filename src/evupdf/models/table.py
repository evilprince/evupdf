"""A table extracted from one PDF page."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field


class ExtractedTable(BaseModel):
    """One ruled table.

    ``rows`` is an array of objects. The keys come from the header cells.
    A missing cell is ``null``.
    """

    model_config = ConfigDict(extra="forbid", frozen=True)

    table_id: str
    page_number: int = Field(ge=1)
    bbox: tuple[float, float, float, float] | None = None
    columns: list[str]
    rows: list[dict[str, str | None]]
