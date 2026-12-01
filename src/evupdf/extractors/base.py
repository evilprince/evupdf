"""Backend interface used by :class:`evupdf.PDFExtractor`."""

from __future__ import annotations

from pathlib import Path
from typing import Protocol

from evupdf.config import ExtractorConfig
from evupdf.models.extraction import ExtractionResult


class PDFBackend(Protocol):
    """Extract a validated local PDF into the raw result model."""

    def extract(
        self,
        path: Path,
        *,
        password: str | None,
        config: ExtractorConfig,
        preserve_coordinates: bool,
    ) -> ExtractionResult:
        """Extract ``path``. The path has already passed file validation."""
