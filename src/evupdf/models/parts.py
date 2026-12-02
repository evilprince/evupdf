"""Auto-parts reading of an extracted document."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class PartLine(BaseModel):
    """One parts row.

    Canonical fields are filled only when a column header matches the
    auto-parts vocabulary and the cell value fits that field. Anything else
    stays in ``extra`` under the printed header. Missing values are ``null``.
    """

    model_config = ConfigDict(extra="forbid", frozen=True)

    part_number: str | None = None
    oem_number: str | None = None
    description: str | None = None
    brand: str | None = None
    quantity: float | None = None
    unit_price: float | None = None
    line_total: float | None = None
    discount: float | None = None
    tax: float | None = None
    hsn: str | None = None
    fitment: str | None = None
    extra: dict[str, str | None] = Field(default_factory=dict)


class PartsDocument(BaseModel):
    """Auto-parts classification for one extracted PDF.

    ``document_type`` is ``parts_invoice`` when a parts row has a price or
    line total, ``parts_list`` when rows are present without prices, and
    ``unknown`` when no parts row was recognized.
    """

    model_config = ConfigDict(extra="forbid", frozen=True)

    document_type: Literal["parts_invoice", "parts_list", "unknown"] = "unknown"
    header: dict[str, str | None] = Field(default_factory=dict)
    lines: list[PartLine] = Field(default_factory=list)
    unmapped: dict[str, str | None] = Field(default_factory=dict)
