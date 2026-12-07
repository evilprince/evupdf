"""Build the versioned JSON query sent to ``plan(session, query)``."""

from __future__ import annotations

import json
from collections.abc import Sequence
from typing import Any

from evupdf.exceptions import DocumentTooLargeError
from evupdf.models.extraction import ExtractionResult
from evupdf.models.page import Page

CONTRACT_VERSION = "1.0"
# Qwen2.5 full context is 131,072 tokens, and generation uses up to 8,192 of them.
# Three characters per token keeps the query inside the remaining window.
_CONTEXT_TOKENS = 131_072
_GENERATION_TOKENS = 8_192
_CHARS_PER_TOKEN = 3
DEFAULT_MAX_QUERY_CHARS = (_CONTEXT_TOKENS - _GENERATION_TOKENS) * _CHARS_PER_TOKEN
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
    instructions: Sequence[str] | None = None,
) -> list[dict[str, Any]]:
    """Split ``document`` into query payloads that fit ``max_query_chars``.

    A page that cannot fit by itself raises :class:`DocumentTooLargeError`.
    Content is not truncated.
    """

    pages = list(document.pages)
    if not pages:
        return [_payload(document, schema, [], index=0, total=1, instructions=instructions)]

    groups: list[list[Page]] = []
    current: list[Page] = []
    for page in pages:
        trial = [*current, page]
        if _fits(document, schema, trial, max_query_chars, instructions):
            current = trial
            continue
        if current:
            groups.append(current)
            current = [page]
            if not _fits(document, schema, current, max_query_chars, instructions):
                raise _too_large(page.page_number, max_query_chars)
            continue
        raise _too_large(page.page_number, max_query_chars)
    if current:
        groups.append(current)

    total = len(groups)
    return [
        _payload(document, schema, group, index=index, total=total, instructions=instructions)
        for index, group in enumerate(groups)
    ]


def dump_query(payload: dict[str, Any]) -> str:
    """Serialize a payload with Unicode preserved."""

    return json.dumps(payload, ensure_ascii=False)


def parse_output(output: str) -> Any:
    """Parse planner text that contains one JSON value.

    The value may be the whole reply or the body of one fenced block. A short
    note around that single value is ignored. Two JSON values are rejected.
    """

    text = output.strip().lstrip("\ufeff")
    fenced = _fenced_body(text)
    if fenced is not None:
        text = fenced
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        found = _first_json_value(text)
        if found is None:
            raise
        value, end = found
        if _first_json_value(text[end:].strip()) is not None:
            message = "Planner output contains more than one JSON value"
            raise json.JSONDecodeError(message, text, end) from None
        return value


def _fenced_body(text: str) -> str | None:
    lines = text.splitlines()
    blocks: list[str] = []
    index = 0
    while index < len(lines):
        if not lines[index].strip().startswith("```"):
            index += 1
            continue
        close = index + 1
        while close < len(lines) and lines[close].strip() != "```":
            close += 1
        if close >= len(lines):
            return None
        blocks.append("\n".join(lines[index + 1 : close]).strip())
        index = close + 1
    if len(blocks) > 1:
        raise json.JSONDecodeError("Planner output contains more than one JSON value", text, 0)
    if len(blocks) == 1:
        return blocks[0]
    return None


def _first_json_value(text: str) -> tuple[Any, int] | None:
    decoder = json.JSONDecoder()
    for index, character in enumerate(text):
        if character not in "{[":
            continue
        try:
            return decoder.raw_decode(text, index)
        except json.JSONDecodeError:
            continue
    return None


def _fits(
    document: ExtractionResult,
    schema: dict[str, Any],
    pages: list[Page],
    max_query_chars: int,
    instructions: Sequence[str] | None,
) -> bool:
    page_count = max(document.page_count, 1)
    payload = _payload(
        document,
        schema,
        pages,
        index=page_count,
        total=page_count,
        instructions=instructions,
    )
    return len(dump_query(payload)) <= max_query_chars


def _payload(
    document: ExtractionResult,
    schema: dict[str, Any],
    pages: list[Page],
    *,
    index: int,
    total: int,
    instructions: Sequence[str] | None = None,
) -> dict[str, Any]:
    selected = pages or list(document.pages)
    start = selected[0].page_number if selected else 0
    end = selected[-1].page_number if selected else 0
    task_instructions = list(_INSTRUCTIONS if instructions is None else instructions)
    if total > 1:
        task_instructions.append(
            f"This request contains pages {start}-{end} of {document.page_count}. "
            "Extract only from these pages."
        )
    return {
        "contract_version": CONTRACT_VERSION,
        "task": {
            "operation": "structured_extraction",
            "instructions": task_instructions,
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
