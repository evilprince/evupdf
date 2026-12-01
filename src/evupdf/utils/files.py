"""Local PDF path checks.

These checks run before PyMuPDF opens the file. They do not execute PDF
contents, and they only read the file header plus filesystem metadata.
"""

from __future__ import annotations

from pathlib import Path

from evupdf.exceptions import FileValidationError, InvalidPDFError, PDFTooLargeError

# The PDF specification allows the "%PDF-" marker to appear within the first
# 1024 bytes so a file can carry a short prefix.
_HEADER_SCAN_BYTES = 1024
_PDF_MARKER = b"%PDF-"


def validate_pdf_path(path: str | Path, *, max_file_size_bytes: int) -> Path:
    """Return a usable PDF path, or raise a typed validation error."""

    candidate = Path(path)
    if not candidate.exists():
        raise FileValidationError(f"File not found: {candidate}")
    if not candidate.is_file():
        raise FileValidationError(f"Path is not a file: {candidate}")
    if candidate.suffix.lower() != ".pdf":
        extension = candidate.suffix or "no extension"
        raise FileValidationError(
            f"Expected a .pdf file, got '{extension}': {candidate.name}. "
            "Rename the file or pass a path that ends in .pdf."
        )

    size = candidate.stat().st_size
    if size > max_file_size_bytes:
        raise PDFTooLargeError(
            f"'{candidate.name}' is {size} bytes, which exceeds the configured "
            f"limit of {max_file_size_bytes} bytes. Raise ExtractorConfig.max_file_size_bytes "
            "if this file is trusted and should be processed."
        )
    if size == 0:
        raise InvalidPDFError(f"'{candidate.name}' is empty and is not a readable PDF.")
    if not _has_pdf_header(candidate):
        raise InvalidPDFError(
            f"'{candidate.name}' does not have a %PDF header in the first "
            f"{_HEADER_SCAN_BYTES} bytes, so it was not opened as a PDF."
        )
    return candidate


def _has_pdf_header(path: Path) -> bool:
    with path.open("rb") as handle:
        prefix = handle.read(_HEADER_SCAN_BYTES)
    return _PDF_MARKER in prefix
