"""Image-only pages contribute the text read from the image."""

import shutil
from pathlib import Path

import pytest
from tests.pdf_factory import write_image_only_pdf, write_pdf, write_scanned_text_pdf

from evupdf import PDFExtractor
from evupdf.config import ExtractorConfig
from evupdf.extractors.ocr import ImageText
from evupdf.models.block import BlockSource, TextBlock
from evupdf.structure.layout import Word

NATIVE = "Invoice Number: INV-001 is readable native text."


def test_image_page_text_comes_from_the_image(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        "evupdf.extractors.pymupdf.recognize_image_page",
        lambda *_args, **_kwargs: ImageText(
            available=True,
            blocks=[
                TextBlock(
                    block_id="p1_b0",
                    text="Rechnung Nummer 4821 Gutachten",
                    bbox=(24, 40, 280, 70),
                    reading_order=0,
                    source=BlockSource(engine="tesseract", confidence=None),
                )
            ],
            words=[
                Word(24, 40, 120, 70, "Rechnung"),
                Word(180, 40, 240, 70, "4821"),
            ],
            detail="",
        ),
    )
    result = PDFExtractor().extract(write_image_only_pdf(tmp_path / "scan.pdf"))

    assert result.text == "Rechnung Nummer 4821 Gutachten"
    assert result.pages[0].blocks[0].source.engine == "tesseract"
    assert result.pages[0].ocr_recommended is False
    assert result.data.fields["Rechnung"] == "4821"
    assert any(warning.code == "ocr_applied" for warning in result.warnings)


def test_missing_tesseract_leaves_the_image_page_empty(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        "evupdf.extractors.pymupdf.recognize_image_page",
        lambda *_args, **_kwargs: ImageText(
            available=False,
            blocks=[],
            words=[],
            detail="Tesseract is not installed",
        ),
    )
    result = PDFExtractor().extract(write_image_only_pdf(tmp_path / "scan.pdf"))

    assert result.pages[0].blocks == []
    assert result.pages[0].ocr_recommended is True
    unavailable = [warning for warning in result.warnings if warning.code == "ocr_unavailable"]
    assert len(unavailable) == 1
    assert "Tesseract is not installed" in unavailable[0].message


def test_a_digital_page_is_not_read_as_an_image(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def refuse(*_args: object, **_kwargs: object) -> ImageText:
        raise AssertionError("native text must not be sent through OCR")

    monkeypatch.setattr("evupdf.extractors.pymupdf.recognize_image_page", refuse)
    result = PDFExtractor().extract(write_pdf(tmp_path / "digital.pdf", [[NATIVE]]))

    assert NATIVE in result.text


def test_ocr_can_be_turned_off(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    def refuse(*_args: object, **_kwargs: object) -> ImageText:
        raise AssertionError("OCR is disabled")

    monkeypatch.setattr("evupdf.extractors.pymupdf.recognize_image_page", refuse)
    result = PDFExtractor(ExtractorConfig(ocr=False)).extract(
        write_image_only_pdf(tmp_path / "scan.pdf")
    )

    assert result.pages[0].blocks == []
    assert result.pages[0].ocr_recommended is True


@pytest.mark.skipif(shutil.which("tesseract") is None, reason="Tesseract is not installed")
def test_tesseract_reads_a_scanned_page(tmp_path: Path) -> None:
    path = write_scanned_text_pdf(tmp_path / "scan.pdf", "Rechnung Nummer 4821")

    result = PDFExtractor().extract(path)

    assert "4821" in result.text
    assert result.pages[0].blocks[0].source.engine == "tesseract"
    assert any(warning.code == "ocr_applied" for warning in result.warnings)
