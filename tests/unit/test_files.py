from __future__ import annotations

from pathlib import Path

import pytest

from evupdf.exceptions import FileValidationError, InvalidPDFError, PDFTooLargeError
from evupdf.utils.files import validate_pdf_path


def test_accepts_pdf_header_after_a_short_prefix(tmp_path: Path) -> None:
    path = tmp_path / "prefixed.pdf"
    path.write_bytes(b"\n\n%PDF-1.7\ntrailer")

    assert validate_pdf_path(path, max_file_size_bytes=1000) == path


def test_missing_file(tmp_path: Path) -> None:
    with pytest.raises(FileValidationError, match="File not found"):
        validate_pdf_path(tmp_path / "missing.pdf", max_file_size_bytes=1000)


def test_directory_is_rejected(tmp_path: Path) -> None:
    with pytest.raises(FileValidationError, match="not a file"):
        validate_pdf_path(tmp_path, max_file_size_bytes=1000)


def test_extension_is_required(tmp_path: Path) -> None:
    path = tmp_path / "notes.txt"
    path.write_bytes(b"%PDF-1.7")

    with pytest.raises(FileValidationError, match="Expected a .pdf file"):
        validate_pdf_path(path, max_file_size_bytes=1000)


def test_empty_file_is_invalid(tmp_path: Path) -> None:
    path = tmp_path / "empty.pdf"
    path.write_bytes(b"")

    with pytest.raises(InvalidPDFError, match="empty"):
        validate_pdf_path(path, max_file_size_bytes=1000)


def test_missing_header_is_invalid(tmp_path: Path) -> None:
    path = tmp_path / "fake.pdf"
    path.write_bytes(b"this is not a pdf")

    with pytest.raises(InvalidPDFError, match="%PDF header"):
        validate_pdf_path(path, max_file_size_bytes=1000)


def test_oversize_file_is_rejected_before_opening(tmp_path: Path) -> None:
    path = tmp_path / "big.pdf"
    path.write_bytes(b"%PDF-1.7\n" + b"x" * 50)

    with pytest.raises(PDFTooLargeError, match="exceeds the configured limit of 20"):
        validate_pdf_path(path, max_file_size_bytes=20)
