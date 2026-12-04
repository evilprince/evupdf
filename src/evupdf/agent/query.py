"""Build the versioned JSON query sent to ``plan(session, query)``."""

from __future__ import annotations

import json
from typing import Any

from evupdf.exceptions import DocumentTooLargeError
from evupdf.models.extraction import ExtractionResult
from evupdf.models.page import Page

CONTRACT_VERSION = "1.0"
DEFAULT_MAX_QUERY_CHARS = 80_000
_INSTRUCTIONS = (
    "Extract values according to the supplied schema.",
    "Use only information present in the document content.",
    "Do not invent missing values.",
    "Return valid JSON matching the schema.",
)


def build_payloads(
    document: ExtractionResult,
    schema: dict[str, Any],
    *,
    max_query_chars: int,
) -> list[dict[str, Any]]:
    """Split ``document`` into query payloads that fit ``max_query_chars``.

    A page that cannot fit by itself raises :class:`DocumentTooLargeError`.
    Content is not truncated.
    """

    pages = list(document.pages)
    if not pages:
        return [_payload(document, schema, [], index=0, total=1)]

    groups: list[list[Page]] = []
    current: list[Page] = []
    for page in pages:
        trial = [*current, page]
        if _fits(document, schema, trial, max_query_chars):
            current = trial
            continue
        if current:
            groups.append(current)
            current = [page]
            if not _fits(document, schema, current, max_query_chars):
                raise _too_large(page.page_number, max_query_chars)
            continue
        raise _too_large(page.page_number, max_query_chars)
    if current:
        groups.append(current)

    total = len(groups)
    return [
        _payload(document, schema, group, index=index, total=total)
        for index, group in enumerate(groups)
    ]


def dump_query(payload: dict[str, Any]) -> str:
    """Serialize a payload with Unicode preserved."""

    return json.dumps(payload, ensure_ascii=False)


def parse_output(output: str) -> Any:
    """Parse planner text that is JSON, or one fenced JSON block."""

    text = output.strip().lstrip("\ufeff")
    if text.startswith("```"):
        lines = text.splitlines()
        if len(lines) >= 2 and lines[-1].strip() == "```":
            text = "\n".join(lines[1:-1]).strip()
    return json.loads(text)


def _fits(
    document: ExtractionResult,
    schema: dict[str, Any],
    pages: list[Page],
    max_query_chars: int,
) -> bool:
    page_count = max(document.page_count, 1)
    payload = _payload(document, schema, pages, index=page_count, total=page_count)
    return len(dump_query(payload)) <= max_query_chars


def _payload(
    document: ExtractionResult,
    schema: dict[str, Any],
    pages: list[Page],
    *,
    index: int,
    total: int,
) -> dict[str, Any]:
    selected = pages or list(document.pages)
    start = selected[0].page_number if selected else 0
    end = selected[-1].page_number if selected else 0
    instructions = list(_INSTRUCTIONS)
    if total > 1:
        instructions.append(
            f"This request contains pages {start}-{end} of {document.page_count}. "
            "Extract only from these pages."
        )
    return {
        "contract_version": CONTRACT_VERSION,
        "task": {
            "operation": "structured_extraction",
            "instructions": instructions,
        },
        "schema": schema,
        "document": {
            "document_id": document.document_id,
            "file_name": document.file_name,
            "page_count": document.page_count,
            "metadata": document.metadata.model_dump(mode="json"),
            "chunk": {
                "index": index,
                "total": total,
                "page_start": start,
                "page_end": end,
            },
            "pages": [_page(page) for page in selected],
        },
    }


def _page(page: Page) -> dict[str, Any]:
    return {
        "page_number": page.page_number,
        "text": page.text,
        "blocks": [
            {
                "block_id": block.block_id,
                "text": block.text,
                "bbox": list(block.bbox) if block.bbox is not None else None,
                "source": block.source.engine,
            }
            for block in page.blocks
        ],
        "tables": [
            {
                "table_id": table.table_id,
                "columns": list(table.columns),
                "rows": table.rows,
            }
            for table in page.tables
        ],
    }


def _too_large(page_number: int, limit: int) -> DocumentTooLargeError:
    return DocumentTooLargeError(
        f"Page {page_number} does not fit in the configured query limit of {limit} characters."
    )
