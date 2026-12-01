"""Text blocks and the engine that produced them."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class BlockSource(BaseModel):
    """Where a block of text came from.

    ``confidence`` is null for native PDF text. EvuPDF does not invent a score
    when the extractor does not provide one.
    """

    model_config = ConfigDict(extra="forbid", frozen=True)

    engine: str
    confidence: float | None = None


class TextBlock(BaseModel):
    """One text block on a page, in extraction order.

    ``bbox`` is ``[x0, y0, x1, y1]`` in PDF points. The origin is the top-left
    of the displayed page, x increases to the right, and y increases downward.
    ``reading_order`` matches that extraction order. A later release can add a
    separate layout-normalized order without replacing this value.
    """

    model_config = ConfigDict(extra="forbid", frozen=True)

    block_id: str
    type: Literal["text"] = "text"
    text: str
    bbox: tuple[float, float, float, float] | None = None
    reading_order: int = Field(ge=0)
    source: BlockSource
