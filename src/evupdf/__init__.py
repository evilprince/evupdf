"""EvuPDF extracts structured, traceable data from PDFs."""

from importlib.metadata import PackageNotFoundError, version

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
    ExtractionResult,
    ExtractionWarning,
    Page,
    TextBlock,
)

try:
    __version__ = version("evupdf")
except PackageNotFoundError:
    __version__ = "0.1.0"

__author__ = "Shubham Meena"
__email__ = "shubham.iit17@gmail.com"

__all__ = [
    "SCHEMA_VERSION",
    "BlockSource",
    "DocumentMetadata",
    "EncryptedPDFError",
    "EvuPDFError",
    "ExtractionResult",
    "ExtractionWarning",
    "ExtractorConfig",
    "FileValidationError",
    "InvalidPDFError",
    "PDFExtractor",
    "PDFTooLargeError",
    "Page",
    "TextBlock",
    "TooManyPagesError",
    "__author__",
    "__email__",
    "__version__",
]
