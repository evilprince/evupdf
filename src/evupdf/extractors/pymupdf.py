"""Native text and layout extraction with PyMuPDF.

The backend reads text and geometry only. It does not run PDF JavaScript,
open attachments, or follow links.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pymupdf

from evupdf.config import ExtractorConfig
from evupdf.exceptions import EncryptedPDFError, InvalidPDFError, TooManyPagesError
from evupdf.models.block import BlockSource, TextBlock
from evupdf.models.document import DocumentMetadata
from evupdf.models.extraction import ExtractionResult, ExtractionWarning
from evupdf.models.page import Page
from evupdf.utils.dates import normalize_pdf_date
from evupdf.utils.hashing import sha256_file

ENGINE = "pymupdf"


class PyMuPDFExtractor:
    """Extract digital PDF text with PyMuPDF."""

    def extract(
        self,
        path: Path,
        *,
        password: str | None,
        config: ExtractorConfig,
        preserve_coordinates: bool,
    ) -> ExtractionResult:
        file_hash = sha256_file(path)
        try:
            document = pymupdf.open(path)
        except Exception as exc:
            raise InvalidPDFError(
                f"Could not open '{path.name}' as a PDF: {exc}. "
                "The file may be truncated or malformed."
            ) from exc

        try:
            return _extract_open_document(
                document,
                path=path,
                file_hash=file_hash,
                password=password,
                config=config,
                preserve_coordinates=preserve_coordinates,
            )
        finally:
            document.close()


def _extract_open_document(
    document: Any,
    *,
    path: Path,
    file_hash: str,
    password: str | None,
    config: ExtractorConfig,
    preserve_coordinates: bool,
) -> ExtractionResult:
    if document.needs_pass and (password is None or not document.authenticate(password)):
        raise EncryptedPDFError(
            f"'{path.name}' is encrypted. Pass the user password to extract(), "
            "or export an unprotected copy of the PDF."
        )

    page_count = int(document.page_count)
    if page_count > config.max_page_count:
        raise TooManyPagesError(
            f"'{path.name}' has {page_count} pages, which exceeds the configured "
            f"limit of {config.max_page_count}. Raise ExtractorConfig.max_page_count "
            "if this document is trusted and should be processed."
        )

    metadata, warnings = _read_metadata(document)
    pages: list[Page] = []
    for index in range(page_count):
        page, page_warnings = _extract_page(
            document[index],
            page_number=index + 1,
            config=config,
            preserve_coordinates=preserve_coordinates,
        )
        pages.append(page)
        warnings.extend(page_warnings)

    return ExtractionResult(
        document_id=file_hash[:16],
        file_name=path.name,
        file_hash=f"sha256:{file_hash}",
        page_count=len(pages),
        metadata=metadata,
        pages=pages,
        warnings=warnings,
    )


def _read_metadata(document: Any) -> tuple[DocumentMetadata, list[ExtractionWarning]]:
    try:
        raw = document.metadata or {}
    except Exception as exc:
        warning = ExtractionWarning(
            code="metadata_unavailable",
            message=f"Document metadata could not be read: {exc}",
        )
        return DocumentMetadata(), [warning]

    if not isinstance(raw, dict):
        warning = ExtractionWarning(
            code="metadata_unavailable",
            message="Document metadata was not a dictionary and was ignored.",
        )
        return DocumentMetadata(), [warning]

    metadata = DocumentMetadata(
        title=_clean_text(raw.get("title")),
        author=_clean_text(raw.get("author")),
        creation_date=normalize_pdf_date(_clean_text(raw.get("creationDate"))),
        modification_date=normalize_pdf_date(_clean_text(raw.get("modDate"))),
        subject=_clean_text(raw.get("subject")),
        keywords=_clean_text(raw.get("keywords")),
        creator=_clean_text(raw.get("creator")),
        producer=_clean_text(raw.get("producer")),
    )
    return metadata, []


def _extract_page(
    page: Any,
    *,
    page_number: int,
    config: ExtractorConfig,
    preserve_coordinates: bool,
) -> tuple[Page, list[ExtractionWarning]]:
    warnings: list[ExtractionWarning] = []
    try:
        width = round(float(page.rect.width), 2)
        height = round(float(page.rect.height), 2)
        rotation = int(page.rotation)
    except Exception as exc:
        warnings.append(
            ExtractionWarning(
                code="page_extraction_failed",
                message=f"Page {page_number} geometry could not be read: {exc}",
                page_number=page_number,
            )
        )
        return (
            Page(
                page_number=page_number,
                width=0.0,
                height=0.0,
                rotation=0,
                ocr_recommended=True,
                blocks=[],
            ),
            warnings,
        )

    if width > config.max_page_dimension_points or height > config.max_page_dimension_points:
        warnings.append(
            ExtractionWarning(
                code="page_dimension_exceeded",
                message=(
                    f"Page {page_number} is {width:.1f} by {height:.1f} points, which exceeds "
                    f"the configured limit of {config.max_page_dimension_points:.1f} points. "
                    "Text was not extracted from this page."
                ),
                page_number=page_number,
            )
        )
        return (
            Page(
                page_number=page_number,
                width=width,
                height=height,
                rotation=rotation,
                ocr_recommended=True,
                blocks=[],
            ),
            warnings,
        )

    try:
        blocks = _text_blocks(
            page,
            page_number=page_number,
            preserve_coordinates=preserve_coordinates,
        )
    except Exception as exc:
        warnings.append(
            ExtractionWarning(
                code="page_extraction_failed",
                message=f"Page {page_number} text could not be extracted: {exc}",
                page_number=page_number,
            )
        )
        blocks = []

    extraction_failed = any(warning.code == "page_extraction_failed" for warning in warnings)
    text = "\n".join(block.text for block in blocks)
    ocr_recommended = True if extraction_failed else _needs_ocr(text, config.ocr_min_text_chars)
    if ocr_recommended and not extraction_failed:
        warnings.append(
            ExtractionWarning(
                code="ocr_recommended",
                message=(
                    f"Page {page_number} has little or no extractable text. "
                    "It may be scanned or image-only, and OCR may be needed."
                ),
                page_number=page_number,
            )
        )

    return (
        Page(
            page_number=page_number,
            width=width,
            height=height,
            rotation=rotation,
            ocr_recommended=ocr_recommended,
            blocks=blocks,
        ),
        warnings,
    )


def _text_blocks(
    page: Any,
    *,
    page_number: int,
    preserve_coordinates: bool,
) -> list[TextBlock]:
    # sort=False keeps PyMuPDF's content-stream order. reading_order records
    # that order; it is not a layout-normalized reading order.
    raw = page.get_text("dict", sort=False)
    if not isinstance(raw, dict):
        raise TypeError("PyMuPDF text extraction did not return a dictionary.")
    raw_blocks = raw.get("blocks", [])
    blocks: list[TextBlock] = []
    for raw_block in raw_blocks:
        if not isinstance(raw_block, dict) or raw_block.get("type") != 0:
            continue
        text = _block_text(raw_block)
        if not text.strip():
            continue
        bbox = _bbox(raw_block.get("bbox")) if preserve_coordinates else None
        blocks.append(
            TextBlock(
                block_id=f"p{page_number}_b{len(blocks)}",
                text=text,
                bbox=bbox,
                reading_order=len(blocks),
                source=BlockSource(engine=ENGINE, confidence=None),
            )
        )
    return blocks


def _block_text(block: dict[str, Any]) -> str:
    lines: list[str] = []
    for line in block.get("lines") or []:
        if not isinstance(line, dict):
            continue
        spans: list[str] = []
        for span in line.get("spans") or []:
            if isinstance(span, dict):
                spans.append(str(span.get("text") or ""))
        lines.append("".join(spans))
    return "\n".join(lines).strip()


def _bbox(value: Any) -> tuple[float, float, float, float] | None:
    if not isinstance(value, (list, tuple)) or len(value) != 4:
        return None
    try:
        x0, y0, x1, y1 = (float(part) for part in value)
    except (TypeError, ValueError):
        return None
    return (round(x0, 2), round(y0, 2), round(x1, 2), round(y1, 2))


def _needs_ocr(text: str, minimum_chars: int) -> bool:
    """Return whether a page has too little native text to trust as complete.

    This is a character-count heuristic. It is not proof that a page is scanned.
    """

    visible = sum(1 for character in text if not character.isspace())
    return visible < minimum_chars


def _clean_text(value: Any) -> str | None:
    if not isinstance(value, str):
        return None
    stripped = value.strip()
    return stripped or None
