"""Typed errors raised by EvuPDF.

Callers can catch :class:`EvuPDFError` for any library failure, or a subclass
when they want to handle a specific case.
"""

from __future__ import annotations


class EvuPDFError(Exception):
    """Base class for errors raised by EvuPDF."""


class FileValidationError(EvuPDFError):
    """The input path is missing, not a file, or has the wrong extension."""


class InvalidPDFError(EvuPDFError):
    """The file is empty, truncated, or not a readable PDF."""


class EncryptedPDFError(EvuPDFError):
    """The PDF requires a password, or the supplied password was rejected."""


class PDFTooLargeError(EvuPDFError):
    """The PDF exceeds the configured maximum file size."""


class TooManyPagesError(EvuPDFError):
    """The PDF exceeds the configured maximum page count."""
