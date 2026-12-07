"""EvuPDF extracts structured, traceable data from PDFs."""

from importlib.metadata import PackageNotFoundError, version

from evupdf.classify import classify_parts
from evupdf.client import PDFExtractor
from evupdf.config import ExtractorConfig
from evupdf.exceptions import (
    AgentConfigurationError,
    AgentConnectionError,
    AgentResponseError,
    DocumentTooLargeError,
    EncryptedPDFError,
    EvuPDFError,
    FileValidationError,
    InvalidPDFError,
    PDFTooLargeError,
    SchemaValidationError,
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
    StructuredExtraction,
    TextBlock,
)
from evupdf.schema.gutachten import GUTACHTEN_SCHEMA

try:
    __version__ = version("evupdf")
except PackageNotFoundError:
    __version__ = "0.5.2"

__author__ = "Shubham Meena"
__email__ = "shubham.iit17@gmail.com"

__all__ = [
    "SCHEMA_VERSION",
    "AgentConfigurationError",
    "AgentConnectionError",
    "AgentResponseError",
    "BlockSource",
    "DocumentMetadata",
    "DocumentTooLargeError",
    "EncryptedPDFError",
    "EvuPDFError",
    "ExtractedTable",
    "ExtractionResult",
    "ExtractionWarning",
    "ExtractorConfig",
    "FileValidationError",
    "GUTACHTEN_SCHEMA",
    "InvalidPDFError",
    "PDFExtractor",
    "PDFTooLargeError",
    "Page",
    "PartLine",
    "PartsDocument",
    "SchemaValidationError",
    "StructuredData",
    "StructuredExtraction",
    "TextBlock",
    "TooManyPagesError",
    "classify_parts",
    "__author__",
    "__email__",
    "__version__",
]
