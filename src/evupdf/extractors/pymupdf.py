"""Text and layout extraction with PyMuPDF.

The backend reads native text and geometry. A page that is only an image is
read with Tesseract when that program is installed. It does not run PDF
JavaScript, open attachments, or follow links.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pymupdf

from evupdf.classify.autoparts import classify_parts
from evupdf.config import ExtractorConfig
from evupdf.exceptions import EncryptedPDFError, InvalidPDFError, TooManyPagesError
from evupdf.extractors.ocr import recognize_image_page
from evupdf.models.block import BlockSource, TextBlock
from evupdf.models.document import DocumentMetadata
from evupdf.models.extraction import ExtractionResult, ExtractionWarning
from evupdf.models.page import Page
from evupdf.models.table import ExtractedTable
from evupdf.structure.assemble import build_structured_data
from evupdf.structure.layout import Word, analyze_layout
from evupdf.structure.tables import table_from_grid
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
    pairs: list[tuple[str, str | None]] = []
    reported: set[str] = set()
    for index in range(page_count):
        page, page_warnings, page_pairs = _extract_page(
            document[index],
            page_number=index + 1,
            config=config,
            preserve_coordinates=preserve_coordinates,
            reported=reported,
        )
        pages.append(page)
        warnings.extend(page_warnings)
        pairs.extend(page_pairs)

    data = build_structured_data(pages, pairs)
    return ExtractionResult(
        document_id=file_hash[:16],
        file_name=path.name,
        file_hash=f"sha256:{file_hash}",
        page_count=len(pages),
        metadata=metadata,
        pages=pages,
        data=data,
        parts=classify_parts(data, page_text="\n".join(page.text for page in pages)),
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
    reported: set[str],
) -> tuple[Page, list[ExtractionWarning], list[tuple[str, str | None]]]:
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
            [],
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
            [],
        )

    try:
        blocks = blocks_from_page(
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

    try:
        tables = _page_tables(
            page,
            page_number=page_number,
            preserve_coordinates=preserve_coordinates,
        )
    except Exception as exc:
        warnings.append(
            ExtractionWarning(
                code="table_extraction_failed",
                message=f"Page {page_number} tables could not be read: {exc}",
                page_number=page_number,
            )
        )
        tables = []

    words: list[Word] = []
    text_failed = any(warning.code == "page_extraction_failed" for warning in warnings)
    if not text_failed:
        try:
            words = words_from_page(page)
        except Exception as exc:
            warnings.append(
                ExtractionWarning(
                    code="page_extraction_failed",
                    message=f"Page {page_number} word positions could not be read: {exc}",
                    page_number=page_number,
                )
            )

    native_text = "\n".join(block.text for block in blocks)
    if (
        config.ocr
        and not text_failed
        and _needs_ocr(native_text, config.ocr_min_text_chars)
        and _page_has_image(page)
    ):
        recognized = recognize_image_page(
            page,
            page_number=page_number,
            language=config.ocr_language,
            dpi=config.ocr_dpi,
            preserve_coordinates=preserve_coordinates,
        )
        recognized_text = "\n".join(block.text for block in recognized.blocks)
        if recognized.available and _visible_count(recognized_text) > _visible_count(native_text):
            blocks = recognized.blocks
            words = recognized.words
            warnings.append(
                ExtractionWarning(
                    code="ocr_applied",
                    message=f"Page {page_number} text was read from the page image.",
                    page_number=page_number,
                )
            )
        elif not recognized.available and "ocr_unavailable" not in reported:
            reported.add("ocr_unavailable")
            warnings.append(
                ExtractionWarning(
                    code="ocr_unavailable",
                    message=(
                        f"Page {page_number} is an image and its text was not read. "
                        f"{recognized.detail}"
                    ),
                    page_number=page_number,
                )
            )

    pairs, aligned = analyze_layout(
        words,
        page_number=page_number,
        excluded_bboxes=[table.bbox for table in tables if table.bbox is not None],
        preserve_coordinates=preserve_coordinates,
        table_index_start=len(tables),
    )
    tables = [*tables, *aligned]
    if not preserve_coordinates:
        tables = [table.model_copy(update={"bbox": None}) for table in tables]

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
            tables=tables,
        ),
        warnings,
        pairs,
    )


def words_from_page(page: Any, textpage: Any = None) -> list[Word]:
    if textpage is None:
        raw_words = page.get_text("words") or []
    else:
        raw_words = page.get_text("words", textpage=textpage) or []
    words: list[Word] = []
    for item in raw_words:
        if not isinstance(item, (list, tuple)) or len(item) < 5:
            continue
        x0, y0, x1, y1, text = item[:5]
        cleaned = str(text).strip()
        if not cleaned:
            continue
        words.append(Word(float(x0), float(y0), float(x1), float(y1), cleaned))
    return words


def _page_tables(
    page: Any,
    *,
    page_number: int,
    preserve_coordinates: bool,
) -> list[ExtractedTable]:
    # use_layout stays off so table detection does not require the separate
    # PyMuPDF layout package. Ruled lines are enough for this pass.
    found = page.find_tables(use_layout=False)
    detected = list(getattr(found, "tables", None) or [])
    tables: list[ExtractedTable] = []
    for raw in detected:
        grid = raw.extract()
        if not isinstance(grid, list):
            continue
        header = getattr(raw, "header", None)
        names = [str(name) for name in (getattr(header, "names", None) or [])]
        header_in_grid = not bool(getattr(header, "external", False))
        # Keep the box for now so words inside a ruled table are not also
        # turned into fields. The caller clears it when coordinates are off.
        bbox = _bbox(getattr(raw, "bbox", None))
        table = table_from_grid(
            table_id=f"p{page_number}_t{len(tables)}",
            page_number=page_number,
            bbox=bbox,
            columns=names,
            grid=grid,
            header_in_grid=header_in_grid,
        )
        if table is not None:
            tables.append(table)
    return tables


def blocks_from_page(
    page: Any,
    *,
    page_number: int,
    preserve_coordinates: bool,
    textpage: Any = None,
    engine: str = ENGINE,
) -> list[TextBlock]:
    # sort=False keeps PyMuPDF's content-stream order. reading_order records
    # that order; it is not a layout-normalized reading order.
    if textpage is None:
        raw = page.get_text("dict", sort=False)
    else:
        raw = page.get_text("dict", textpage=textpage, sort=False)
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
                source=BlockSource(engine=engine, confidence=None),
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
    """Return whether a page has too little text to trust as complete.

    This is a character-count heuristic. It is not proof that a page is scanned.
    """

    return _visible_count(text) < minimum_chars


def _visible_count(text: str) -> int:
    return sum(1 for character in text if not character.isspace())


def _page_has_image(page: Any) -> bool:
    try:
        return bool(page.get_images(full=True))
    except Exception:
        return False


def _clean_text(value: Any) -> str | None:
    if not isinstance(value, str):
        return None
    stripped = value.strip()
    return stripped or None
