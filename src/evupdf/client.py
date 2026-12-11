"""The public extraction client."""

from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path
from typing import Any

from evupdf.agent.evuedit import EvueditClient
from evupdf.agent.query import DEFAULT_MAX_QUERY_CHARS
from evupdf.agent.structured import AgentClient, run_structured_extraction
from evupdf.config import ExtractorConfig
from evupdf.exceptions import AgentConfigurationError
from evupdf.extractors.images import save_embedded_images
from evupdf.extractors.pymupdf import PyMuPDFExtractor
from evupdf.models.agent import StructuredExtraction
from evupdf.models.extraction import ExtractionResult
from evupdf.schema.gutachten import (
    GUTACHTEN_INSTRUCTIONS,
    GUTACHTEN_LIST_PATHS,
    GUTACHTEN_SCHEMA,
    finish_gutachten,
    normalize_gutachten_chunk,
)
from evupdf.utils.files import validate_pdf_path


class _BoundConfig:
    """Extraction limits, plus the call that stores the Evuedit server."""

    def __init__(self, limits: ExtractorConfig, owner: PDFExtractor) -> None:
        self._limits = limits
        self._owner = owner

    def __getattr__(self, name: str) -> Any:
        return getattr(self._limits, name)

    def __call__(self, server_url: str, server_token: str) -> PDFExtractor:
        url = server_url.strip()
        token = server_token.strip()
        if not url or not token:
            raise AgentConfigurationError("server_url and server_token are required")
        self._owner._server_url = url
        self._owner._server_token = token
        return self._owner


class PDFExtractor:
    """Extract text, pages, and layout from a local digital PDF.

    Extraction reads the file on disk. It does not call a network service or
    an AI provider. A page that is only an image is read with Tesseract when
    that program is installed. Otherwise the page is flagged ``ocr_recommended``.

    Example:
        >>> from evupdf import PDFExtractor
        >>> document = PDFExtractor().extract("invoice.pdf")
        >>> document.save_json("invoice.json")
    """

    def __init__(self, config: ExtractorConfig | None = None) -> None:
        self._limits = config if config is not None else ExtractorConfig()
        self._server_url = ""
        self._server_token = ""
        self.config = _BoundConfig(self._limits, self)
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
            max_file_size_bytes=self._limits.max_file_size_bytes,
        )
        if preserve_coordinates is None:
            keep_coordinates = self._limits.preserve_coordinates
        else:
            keep_coordinates = preserve_coordinates
        return self._backend.extract(
            validated,
            password=password,
            config=self._limits,
            preserve_coordinates=keep_coordinates,
        )

    def extract_structured(
        self,
        path: str | Path,
        *,
        schema: Mapping[str, Any],
        session: str | None = None,
        password: str | None = None,
        agent: AgentClient | None = None,
        max_query_chars: int = DEFAULT_MAX_QUERY_CHARS,
    ) -> StructuredExtraction:
        """Extract ``path`` and fill ``schema`` through the Evuedit planner.

        ``extract`` still runs locally. A server set with
        ``config(server_url, server_token)`` is used first. Otherwise the
        client is built from ``EVUEDIT_SERVER_URL`` and ``EVUEDIT_CLIENT_TOKEN``.
        The published client sends a short ``plan`` to select the text tool.
        Page text goes to ``extract_structured_pages``, which chunks it under
        the server prompt limit.

        The returned document is the local extraction. ``data`` is the merged
        extraction after it matched ``schema``. Printed text is sent as page
        text, not as the plan query.

        Raises:
            AgentConfigurationError: The session, query limit, or agent
                environment is unusable.
            AgentConnectionError: The planner connection failed.
            AgentResponseError: The planner text was not JSON.
            SchemaValidationError: The output missed the schema, or chunks
                disagreed.
            DocumentTooLargeError: A single page exceeds ``max_query_chars``.
        """

        document = self.extract(path, password=password)
        if agent is not None:
            client: AgentClient = agent
        elif self._server_url and self._server_token:
            client = EvueditClient(base_url=self._server_url, token=self._server_token)
        else:
            client = EvueditClient.from_env()
        return run_structured_extraction(
            document,
            schema,
            client=client,
            session=session,
            max_query_chars=max_query_chars,
        )

    def extract_images(
        self,
        path: str | Path,
        output_path: str | Path,
        *,
        password: str | None = None,
    ) -> list[dict[str, Any]]:
        """Save each unique embedded image under ``output_path``.

        Pass the asset directory with the PDF path. This does not call Evuedit.
        A repeated picture is written once. Each record's ``path`` is that
        directory plus the file name.
        """

        validated = validate_pdf_path(path, max_file_size_bytes=self._limits.max_file_size_bytes)
        return save_embedded_images(validated, Path(output_path), password=password)

    def extract_gutachten(
        self,
        path: str | Path,
        *,
        session: str | None = None,
        password: str | None = None,
        agent: AgentClient | None = None,
        max_query_chars: int = DEFAULT_MAX_QUERY_CHARS,
        output_path: str | Path | None = None,
    ) -> StructuredExtraction:
        """Extract an autoparts Gutachten and fill the English appraisal schema.

        ``extract`` still runs locally, including one row per printed
        Ersatzteile part. A short plan selects the inference text tool. The
        pages and the Gutachten instructions then go to
        ``extract_structured_pages``, which chunks the text under the server
        prompt limit. EvuPDF does not call a parts catalog.
        Missing prices stay null. The category checklist is applied after the
        reply. A printed gross Restwert sets the Parts Auction maximum from the
        Sahelo band, and the other three channels keep the estimated range.
        A field that disagrees across chunks keeps
        the first value and is listed under validationMetadata.contradictions.
        When ``output_path`` is set, unique embedded images are written in that
        directory and ``imageExtracted`` is added to the appraisal after the
        reply is checked. Those paths are not sent to the inference agent.

        Raises:
            AgentConfigurationError: The session, query limit, or agent
                environment is unusable.
            AgentConnectionError: The planner connection failed.
            AgentResponseError: The planner text was not JSON.
            SchemaValidationError: The output missed the schema.
            DocumentTooLargeError: A single page exceeds ``max_query_chars``.
        """

        document = self.extract(path, password=password)
        if agent is not None:
            client: AgentClient = agent
        elif self._server_url and self._server_token:
            client = EvueditClient(base_url=self._server_url, token=self._server_token)
        else:
            client = EvueditClient.from_env()
        result = run_structured_extraction(
            document,
            GUTACHTEN_SCHEMA,
            client=client,
            session=session,
            max_query_chars=max_query_chars,
            instructions=GUTACHTEN_INSTRUCTIONS,
            list_paths=GUTACHTEN_LIST_PATHS,
            postprocess=finish_gutachten,
            prepare=normalize_gutachten_chunk,
            accept_conflicts=True,
        )
        if output_path is None or not isinstance(result.data, dict):
            return result
        images = self.extract_images(path, output_path, password=password)
        return result.model_copy(update={"data": {**result.data, "imageExtracted": images}})
