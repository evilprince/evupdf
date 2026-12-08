"""Read text from a page that is only an image.

PyMuPDF calls Tesseract. EvuPDF does not download a model and does not send
the image to Evuedit. When Tesseract is not installed, the page stays empty
and the caller records that OCR was unavailable.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from evupdf.models.block import TextBlock
from evupdf.structure.layout import Word

OCR_ENGINE = "tesseract"


class _OcrUnavailable(Exception):
    """Tesseract could not read this page."""


@dataclass(frozen=True)
class ImageText:
    """Text recognized in a page image."""

    available: bool
    blocks: list[TextBlock]
    words: list[Word]
    detail: str


def recognize_image_page(
    page: Any,
    *,
    page_number: int,
    language: str,
    dpi: int,
    preserve_coordinates: bool,
) -> ImageText:
    """Read one image page. ``available`` is false when Tesseract cannot run."""

    try:
        textpage = _open_textpage(page, language=language, dpi=dpi)
    except _OcrUnavailable as exc:
        return ImageText(available=False, blocks=[], words=[], detail=str(exc))

    from evupdf.extractors.pymupdf import blocks_from_page, words_from_page

    try:
        blocks = blocks_from_page(
            page,
            page_number=page_number,
            preserve_coordinates=preserve_coordinates,
            textpage=textpage,
            engine=OCR_ENGINE,
        )
        words = words_from_page(page, textpage=textpage)
    except Exception as exc:
        return ImageText(available=False, blocks=[], words=[], detail=_short(exc))
    return ImageText(available=True, blocks=blocks, words=words, detail="")


def _open_textpage(page: Any, *, language: str, dpi: int) -> Any:
    languages = [language]
    if language != "eng":
        languages.append("eng")
    detail = "Tesseract is not installed"
    for candidate in languages:
        try:
            return page.get_textpage_ocr(language=candidate, dpi=dpi, full=False)
        except Exception as exc:
            detail = _short(exc)
            lowered = detail.lower()
            if "not installed" in lowered or "no tessdata" in lowered:
                break
    raise _OcrUnavailable(detail)


def _short(exc: Exception) -> str:
    return " ".join(str(exc).split())[:240]
