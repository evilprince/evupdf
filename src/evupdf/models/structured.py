"""Structured view built from raw PDF text. No model output is invented."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field


class StructuredData(BaseModel):
    """Key-value fields and tables found in the extracted text.

    ``fields`` contains pairs found from a colon or from a wide horizontal gap.
    ``tables`` contains one array per table. A table comes from ruling lines,
    from three or more aligned columns, or from a heading over numeric rows.
    No schema or language model is used. Raw pages and blocks are kept.
    """

    model_config = ConfigDict(extra="forbid", frozen=True)

    fields: dict[str, str | None] = Field(default_factory=dict)
    tables: list[list[dict[str, str | None]]] = Field(default_factory=list)
