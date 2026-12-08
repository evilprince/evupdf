"""Configuration for PDF extraction.

Python objects are the supported configuration format. Secrets are not part of
extraction configuration because raw extraction does not call external services.
"""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field


class ExtractorConfig(BaseModel):
    """Limits and extraction options for :class:`evupdf.PDFExtractor`.

    Attributes:
        max_file_size_bytes: Reject files larger than this many bytes.
        max_page_count: Reject documents with more pages than this.
        max_page_dimension_points: Skip text extraction on a page whose
            displayed width or height exceeds this size, in PDF points.
        ocr_min_text_chars: Flag a page when its extracted text has fewer
            non-whitespace characters than this. ``0`` disables the flag
            and skips OCR.
        ocr: Read an image-only page with Tesseract when this is true.
        ocr_language: Tesseract language string. ``deu+eng`` reads a German
            appraisal that also contains English words.
        ocr_dpi: Resolution used when an image page is read.
        preserve_coordinates: Include a bounding box on each text block.
    """

    model_config = ConfigDict(extra="forbid", frozen=True)

    max_file_size_bytes: int = Field(default=50 * 1024 * 1024, gt=0)
    max_page_count: int = Field(default=500, gt=0)
    max_page_dimension_points: float = Field(default=14_400, gt=0)
    ocr_min_text_chars: int = Field(default=20, ge=0)
    ocr: bool = True
    ocr_language: str = Field(default="deu+eng", min_length=1)
    ocr_dpi: int = Field(default=300, ge=72, le=600)
    preserve_coordinates: bool = True
