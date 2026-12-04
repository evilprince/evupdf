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


class AgentConfigurationError(EvuPDFError):
    """Structured extraction was requested without a usable agent setting."""


class AgentConnectionError(EvuPDFError):
    """The Evuedit planner connection failed before a result arrived."""


class AgentResponseError(EvuPDFError):
    """The planner responded, but the text was not usable structured data.

    ``output`` is the raw planner text when the server sent one. The
    exception message does not repeat that text.
    """

    def __init__(self, message: str, *, output: str = "") -> None:
        super().__init__(message)
        self.output = output


class SchemaValidationError(EvuPDFError):
    """Agent output or a caller schema failed validation.

    ``path`` is a dotted field path. ``conflicts`` lists values that
    disagreed across chunks.
    """

    def __init__(
        self,
        message: str,
        *,
        path: str = "",
        conflicts: list[dict[str, object]] | None = None,
    ) -> None:
        super().__init__(message)
        self.path = path
        self.conflicts = conflicts or []


class DocumentTooLargeError(EvuPDFError):
    """One page cannot fit in the configured agent query limit."""
