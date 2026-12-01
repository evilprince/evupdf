"""Document-level metadata copied from the PDF information dictionary."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict


class DocumentMetadata(BaseModel):
    """Metadata fields that were present on the PDF.

    Empty PDF metadata values are returned as ``None``. Dates are ISO 8601
    when EvuPDF can parse them, and the original string otherwise.
    """

    model_config = ConfigDict(extra="forbid", frozen=True)

    title: str | None = None
    author: str | None = None
    creation_date: str | None = None
    modification_date: str | None = None
    subject: str | None = None
    keywords: str | None = None
    creator: str | None = None
    producer: str | None = None
