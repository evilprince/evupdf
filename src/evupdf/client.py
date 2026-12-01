"""The public extraction client."""

from __future__ import annotations

from pathlib import Path

from evupdf.config import ExtractorConfig
from evupdf.extractors.pymupdf import PyMuPDFExtractor
from evupdf.models.extraction import ExtractionResult
from evupdf.utils.files import validate_pdf_path


class PDFExtractor:
    """Extract text, pages, and layout from a local digital PDF.

    Extraction reads the file on disk. It does not call a network service, an
    OCR engine, or an AI provider. Pages with little or no native text are
    flagged with an ``ocr_recommended`` warning; OCR itself is not run.

    Example:
        >>> from evupdf import PDFExtractor
        >>> document = PDFExtractor().extract("invoice.pdf")
        >>> document.save_json("invoice.json")
    """

    def __init__(self, config: ExtractorConfig | None = None) -> None:
        self.config = config if config is not None else ExtractorConfig()
        self._backend = PyMuPDFExtractor()

    def extract(
        self,
        path: str | Path,
        *,
        password: str | None = None,
        preserve_coordinates: bool | None = None,
    ) -> ExtractionResult:
        """Extract ``path`` and return a validated raw result.

        Args:
            path: Filesystem path to a ``.pdf`` file.
            password: User password for an encrypted PDF. Omit this for a
                PDF that is not password protected. The password is not
                copied into the result or its JSON.
            preserve_coordinates: Include a bounding box on each text block.
                ``None`` uses ``config.preserve_coordinates``.

        Returns:
            The raw document, including page geometry, text blocks, metadata,
            and warnings.

        Coordinates are PDF points (1/72 inch) on the displayed page. The
        origin is the top-left corner, x increases to the right, and y
        increases downward. ``page.width`` and ``page.height`` use that same
        space, after page rotation.

        Raises:
            FileValidationError: The path is missing, not a file, or not a
                ``.pdf`` path.
            PDFTooLargeError: The file exceeds ``config.max_file_size_bytes``.
            InvalidPDFError: The file is empty, missing a PDF header, or
                PyMuPDF cannot read it.
            EncryptedPDFError: A password is required and was missing or wrong.
            TooManyPagesError: The document exceeds ``config.max_page_count``.
        """

        validated = validate_pdf_path(
            path,
            max_file_size_bytes=self.config.max_file_size_bytes,
        )
        if preserve_coordinates is None:
            keep_coordinates = self.config.preserve_coordinates
        else:
            keep_coordinates = preserve_coordinates
        return self._backend.extract(
            validated,
            password=password,
            config=self.config,
            preserve_coordinates=keep_coordinates,
        )
