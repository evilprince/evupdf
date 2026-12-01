"""A single extracted PDF page."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from evupdf.models.block import TextBlock


class Page(BaseModel):
    """One page of raw extraction.

    Page numbers are 1-based. ``width`` and ``height`` are the displayed page
    size in PDF points after rotation. ``tables`` is reserved and empty until
    table extraction exists.
    """

    model_config = ConfigDict(extra="forbid", frozen=True)

    page_number: int = Field(ge=1)
    width: float = Field(ge=0)
    height: float = Field(ge=0)
    rotation: int = 0
    extraction_method: Literal["pymupdf"] = "pymupdf"
    ocr_recommended: bool
    blocks: list[TextBlock] = Field(default_factory=list)
    tables: list[Any] = Field(default_factory=list)

    @property
    def text(self) -> str:
        """Block text joined by newlines, in extraction order."""

        return "\n".join(block.text for block in self.blocks)
