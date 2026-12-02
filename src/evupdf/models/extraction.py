"""Versioned raw extraction result."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from evupdf.exceptions import FileValidationError
from evupdf.models.document import DocumentMetadata
from evupdf.models.page import Page
from evupdf.models.parts import PartsDocument
from evupdf.models.structured import StructuredData

SCHEMA_VERSION: Literal["1.0"] = "1.0"


class ExtractionWarning(BaseModel):
    """A machine-readable warning attached to a raw extraction result."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    code: str
    message: str
    page_number: int | None = Field(default=None, ge=1)


class ExtractionResult(BaseModel):
    """Raw extraction for one PDF.

    This object is the source evidence. It is not an interpretation of the
    document, and it does not fill missing metadata with guessed values.
    """

    model_config = ConfigDict(extra="forbid", frozen=True)

    schema_version: Literal["1.0"] = SCHEMA_VERSION
    document_id: str
    file_name: str
    file_hash: str
    mime_type: Literal["application/pdf"] = "application/pdf"
    page_count: int = Field(ge=0)
    metadata: DocumentMetadata
    pages: list[Page]
    data: StructuredData = Field(default_factory=StructuredData)
    parts: PartsDocument = Field(default_factory=PartsDocument)
    warnings: list[ExtractionWarning] = Field(default_factory=list)

    @model_validator(mode="after")
    def _pages_match_count(self) -> ExtractionResult:
        if self.page_count != len(self.pages):
            raise ValueError(
                f"page_count is {self.page_count}, but {len(self.pages)} pages were provided."
            )
        expected = list(range(1, len(self.pages) + 1))
        actual = [page.page_number for page in self.pages]
        if actual != expected:
            raise ValueError(f"Page numbers must be 1-based and contiguous, got {actual}.")
        return self

    @property
    def text(self) -> str:
        """Non-empty page text joined by a blank line. This is not included in the JSON."""

        return "\n\n".join(page.text for page in self.pages if page.text)

    @property
    def meta(self) -> dict[str, Any]:
        """Appraisal values in the meta.json shape.

        ``to_json()`` still returns the raw extraction document. This property
        is a separate response: vehicle, owner, prices, and spare parts.
        Missing values are null or empty.
        """

        from evupdf.schema.meta import build_meta_document

        return build_meta_document(self)

    def to_dict(self) -> dict[str, Any]:
        """Return JSON-compatible data for this result."""

        return self.model_dump(mode="json")

    def to_json(self, *, indent: int | None = 2) -> str:
        """Serialize this result to a JSON string."""

        return self.model_dump_json(indent=indent)

    def save_json(self, path: str | Path, *, indent: int | None = 2) -> None:
        """Write this result as UTF-8 JSON.

        Raises:
            FileValidationError: The destination directory does not exist.
        """

        destination = Path(path)
        parent = destination.parent
        if parent != Path(".") and not parent.exists():
            raise FileValidationError(
                f"Output directory does not exist: {parent}. Create it before saving JSON."
            )
        destination.write_text(self.to_json(indent=indent) + "\n", encoding="utf-8")
