from __future__ import annotations

import pymupdf
import pytest
from tests.pdf_factory import (
    write_image_only_pdf,
    write_invoice_pdf,
    write_layout_pdf,
    write_parts_invoice_pdf,
    write_pdf,
)

from evupdf import PDFExtractor
from evupdf.config import ExtractorConfig
from evupdf.exceptions import (
    EncryptedPDFError,
    InvalidPDFError,
    PDFTooLargeError,
    TooManyPagesError,
)
from evupdf.models import ExtractionResult

NATIVE = "Invoice Number: INV-001 is readable native text."


def test_extracts_text_metadata_and_coordinates(tmp_path) -> None:
    path = tmp_path / "nested-folder-name" / "invoice.pdf"
    path.parent.mkdir()
    write_pdf(
        path,
        [[NATIVE, "Second line of the invoice"]],
        metadata={
            "title": "Test Invoice",
            "author": "EvuPDF",
            "creationDate": "D:20240115103000Z",
            "subject": "  ",
        },
    )

    result = PDFExtractor().extract(str(path))

    assert isinstance(result, ExtractionResult)
    assert result.schema_version == "1.0"
    assert result.file_name == "invoice.pdf"
    assert result.mime_type == "application/pdf"
    assert result.page_count == 1
    assert result.metadata.title == "Test Invoice"
    assert result.metadata.author == "EvuPDF"
    assert result.metadata.creation_date == "2024-01-15T10:30:00+00:00"
    assert result.metadata.subject is None
    assert result.file_hash.startswith("sha256:")
    assert result.document_id == result.file_hash.removeprefix("sha256:")[:16]
    assert NATIVE in result.text
    assert "Second line of the invoice" in result.text
    assert "nested-folder-name" not in result.to_json()

    page = result.pages[0]
    assert page.page_number == 1
    assert page.extraction_method == "pymupdf"
    assert page.ocr_recommended is False
    assert page.rotation == 0
    assert page.width > 0
    assert page.height > 0
    assert page.tables == []
    assert len(page.blocks) >= 2
    assert page.blocks[0].block_id == "p1_b0"
    assert page.blocks[0].source.engine == "pymupdf"
    assert page.blocks[0].source.confidence is None
    assert page.blocks[0].reading_order == 0
    assert page.blocks[1].reading_order == 1

    first_box = page.blocks[0].bbox
    second_box = page.blocks[1].bbox
    assert first_box is not None
    assert second_box is not None
    assert first_box[1] < second_box[1]
    for box in (first_box, second_box):
        assert 0 <= box[0] <= page.width
        assert 0 <= box[2] <= page.width + 1
        assert 0 <= box[1] <= page.height
        assert 0 <= box[3] <= page.height + 1

    restored = ExtractionResult.model_validate_json(result.to_json())
    assert restored == result
    assert not any(warning.code == "ocr_recommended" for warning in result.warnings)


def test_fields_are_key_value_pairs_and_tables_are_arrays(tmp_path) -> None:
    path = write_invoice_pdf(tmp_path / "invoice.pdf")

    result = PDFExtractor().extract(path)
    payload = result.to_dict()["data"]

    assert payload["fields"] == {"Invoice Number": "INV-001", "Currency": "INR"}
    assert payload["tables"] == [
        [
            {"Item": "Laptop", "Qty": "2", "Amount": "80000"},
            {"Item": "Mouse", "Qty": "1", "Amount": "500"},
        ]
    ]
    assert "text" not in payload
    assert result.pages[0].tables[0].table_id == "p1_t0"
    assert result.pages[0].tables[0].page_number == 1


def test_layout_pairs_and_borderless_columns_need_no_schema(tmp_path) -> None:
    path = write_layout_pdf(tmp_path / "layout.pdf")

    result = PDFExtractor().extract(path)

    assert result.data.fields == {"Name": "Ada", "City": "Pune"}
    assert "This is a normal sentence with ordinary word spacing." not in result.data.fields
    assert result.data.tables == [
        [
            {"Item": "Laptop", "Qty": "2", "Amount": "80000"},
            {"Item": "Mouse", "Qty": "1", "Amount": "500"},
        ]
    ]


def test_parts_invoice_is_classified_without_a_schema(tmp_path) -> None:
    path = write_parts_invoice_pdf(tmp_path / "parts.pdf")

    parts = PDFExtractor().extract(path).parts

    assert parts.document_type == "parts_invoice"
    assert parts.header["invoice_number"] == "INV-9"
    assert parts.unmapped["Counter"] == "Front desk"
    assert parts.lines[0].part_number == "90915-YZZE1"
    assert parts.lines[0].description == "Oil Filter"
    assert parts.lines[0].quantity == 4
    assert parts.lines[0].unit_price == 850
    assert parts.lines[0].extra["Bin"] == "A1"


def test_extract_is_deterministic(tmp_path) -> None:
    path = write_pdf(tmp_path / "stable.pdf", [[NATIVE]])
    extractor = PDFExtractor()

    assert extractor.extract(path) == extractor.extract(path)


def test_multi_page_numbering_and_mixed_text(tmp_path) -> None:
    path = write_pdf(
        tmp_path / "mixed.pdf",
        [
            [NATIVE],
            [],
        ],
    )

    result = PDFExtractor().extract(path)

    assert result.page_count == 2
    assert [page.page_number for page in result.pages] == [1, 2]
    assert result.pages[0].ocr_recommended is False
    assert result.pages[1].ocr_recommended is True
    assert result.pages[1].blocks == []
    assert result.text == result.pages[0].text
    codes = [(warning.code, warning.page_number) for warning in result.warnings]
    assert ("ocr_recommended", 2) in codes
    assert ("ocr_recommended", 1) not in codes


def test_image_only_page_recommends_ocr(tmp_path) -> None:
    path = write_image_only_pdf(tmp_path / "scan.pdf")

    result = PDFExtractor(ExtractorConfig(ocr=False)).extract(path)

    assert result.pages[0].blocks == []
    assert result.pages[0].ocr_recommended is True
    assert result.warnings[0].code == "ocr_recommended"


def test_rotated_page_reports_rotation(tmp_path) -> None:
    path = write_pdf(tmp_path / "rotated.pdf", [[NATIVE]], rotations={0: 90})

    page = PDFExtractor().extract(path).pages[0]

    assert page.rotation == 90
    assert NATIVE in page.text


def test_unicode_text_is_preserved(tmp_path) -> None:
    path = tmp_path / "unicode.pdf"
    document = pymupdf.open()
    page = document.new_page()
    page.insert_text((72, 72), "Café résumé", fontsize=12)
    page.insert_text((72, 110), "こんにちは", fontname="japan", fontsize=12)
    document.save(path)
    document.close()

    text = PDFExtractor().extract(path).text

    assert "Café résumé" in text
    assert "こんにちは" in text


def test_preserve_coordinates_can_be_disabled(tmp_path) -> None:
    path = write_pdf(tmp_path / "coords.pdf", [[NATIVE]])

    result = PDFExtractor().extract(path, preserve_coordinates=False)

    assert result.pages[0].blocks[0].bbox is None


def test_uppercase_extension_is_accepted(tmp_path) -> None:
    path = write_pdf(tmp_path / "REPORT.PDF", [[NATIVE]])

    assert PDFExtractor().extract(path).file_name == "REPORT.PDF"


def test_zero_ocr_threshold_disables_the_flag(tmp_path) -> None:
    path = write_pdf(tmp_path / "blank.pdf", [[]])
    result = PDFExtractor(ExtractorConfig(ocr_min_text_chars=0)).extract(path)

    assert result.pages[0].ocr_recommended is False
    assert result.warnings == []


def test_password_unlocks_and_is_not_copied_into_the_result(tmp_path) -> None:
    password = "correct-horse"
    path = write_pdf(tmp_path / "secret.pdf", [[NATIVE]], password=password)

    result = PDFExtractor().extract(path, password=password)

    assert NATIVE in result.text
    assert password not in result.to_json()


def test_encrypted_pdf_without_password(tmp_path) -> None:
    path = write_pdf(tmp_path / "locked.pdf", [[NATIVE]], password="correct-horse")

    with pytest.raises(EncryptedPDFError, match="encrypted") as raised:
        PDFExtractor().extract(path, password="wrong-password")

    assert "wrong-password" not in str(raised.value)
    assert "correct-horse" not in str(raised.value)


def test_encrypted_pdf_requires_a_password(tmp_path) -> None:
    path = write_pdf(tmp_path / "locked.pdf", [[NATIVE]], password="correct-horse")

    with pytest.raises(EncryptedPDFError):
        PDFExtractor().extract(path)


def test_malformed_pdf(tmp_path) -> None:
    path = tmp_path / "broken.pdf"
    path.write_bytes(b"%PDF-1.4\nthis is not a complete pdf")

    with pytest.raises(InvalidPDFError, match="Could not open"):
        PDFExtractor().extract(path)


def test_file_size_limit(tmp_path) -> None:
    path = write_pdf(tmp_path / "small.pdf", [[NATIVE]])

    with pytest.raises(PDFTooLargeError, match="max_file_size_bytes"):
        PDFExtractor(ExtractorConfig(max_file_size_bytes=32)).extract(path)


def test_page_count_limit(tmp_path) -> None:
    path = write_pdf(tmp_path / "two.pdf", [[NATIVE], [NATIVE]])

    with pytest.raises(TooManyPagesError, match="max_page_count"):
        PDFExtractor(ExtractorConfig(max_page_count=1)).extract(path)


def test_failed_page_keeps_the_rest_of_the_document(tmp_path, monkeypatch) -> None:
    path = write_pdf(tmp_path / "partial.pdf", [[NATIVE], [NATIVE]])
    original = pymupdf.Page.get_text

    def flaky(self, *args, **kwargs):
        if self.number == 1:
            raise RuntimeError("page boom")
        return original(self, *args, **kwargs)

    monkeypatch.setattr(pymupdf.Page, "get_text", flaky)
    result = PDFExtractor().extract(path)

    assert NATIVE in result.pages[0].text
    assert result.pages[1].blocks == []
    assert result.pages[1].ocr_recommended is True
    failed = [warning for warning in result.warnings if warning.code == "page_extraction_failed"]
    assert len(failed) == 1
    assert failed[0].page_number == 2
    assert "page boom" in failed[0].message


def test_oversized_page_is_skipped(tmp_path) -> None:
    path = write_pdf(tmp_path / "wide.pdf", [[NATIVE]])
    result = PDFExtractor(ExtractorConfig(max_page_dimension_points=10)).extract(path)

    assert result.pages[0].blocks == []
    assert result.warnings[0].code == "page_dimension_exceeded"
    assert result.pages[0].width > 10
