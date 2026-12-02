"""EvuPDF extracts structured, traceable data from PDFs."""

from importlib.metadata import PackageNotFoundError, version

from evupdf.classify import classify_parts
from evupdf.client import PDFExtractor
from evupdf.config import ExtractorConfig
from evupdf.exceptions import (
    EncryptedPDFError,
    EvuPDFError,
    FileValidationError,
    InvalidPDFError,
    PDFTooLargeError,
    TooManyPagesError,
)
from evupdf.models import (
    SCHEMA_VERSION,
    BlockSource,
    DocumentMetadata,
    ExtractedTable,
    ExtractionResult,
    ExtractionWarning,
    Page,
    PartLine,
    PartsDocument,
    StructuredData,
    TextBlock,
)

try:
    __version__ = version("evupdf")
except PackageNotFoundError:
    __version__ = "0.3.0"

__author__ = "Shubham Meena"
__email__ = "shubham.iit17@gmail.com"

__all__ = [
    "SCHEMA_VERSION",
    "BlockSource",
    "DocumentMetadata",
    "EncryptedPDFError",
    "EvuPDFError",
    "ExtractedTable",
    "ExtractionResult",
    "ExtractionWarning",
    "ExtractorConfig",
    "FileValidationError",
    "InvalidPDFError",
    "PDFExtractor",
    "PDFTooLargeError",
    "Page",
    "PartLine",
    "PartsDocument",
    "StructuredData",
    "TextBlock",
    "TooManyPagesError",
    "classify_parts",
    "__author__",
    "__email__",
    "__version__",
]
