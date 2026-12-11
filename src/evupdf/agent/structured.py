"""Run schema-constrained extraction through an Evuedit planner client."""

from __future__ import annotations

import json
from collections.abc import Callable, Mapping, Sequence
from typing import Any, Protocol

from evupdf.agent.merge import merge_values
from evupdf.agent.query import DEFAULT_MAX_QUERY_CHARS, build_payloads, dump_query, parse_output
from evupdf.exceptions import AgentConfigurationError, AgentResponseError, SchemaValidationError
from evupdf.models.agent import AgentReply, StructuredExtraction, ValidationReport
from evupdf.models.extraction import ExtractionResult
from evupdf.validation.schema import normalize_schema, validate_instance


class AgentClient(Protocol):
    """The ``plan(session, query)`` method EvuPDF needs from a planner."""

    def plan(self, session: str | None, query: str, *, agent: str | None = None) -> AgentReply:
        """Return the raw planner reply for one query string."""


def run_structured_extraction(
    document: ExtractionResult,
    schema: Mapping[str, Any],
    *,
    client: AgentClient,
    session: str | None = None,
    max_query_chars: int = DEFAULT_MAX_QUERY_CHARS,
    instructions: Sequence[str] | None = None,
    list_paths: frozenset[str] = frozenset(),
    postprocess: Callable[[Any], Any] | None = None,
    prepare: Callable[[Any], Any] | None = None,
    accept_conflicts: bool = False,
) -> StructuredExtraction:
    """Validate ``schema``, query the planner, and merge chunk results."""

    if session is not None and not session.strip():
        raise AgentConfigurationError("session must be a non-empty string when provided")
    if max_query_chars < 1:
        raise AgentConfigurationError("max_query_chars must be positive")

    json_schema = normalize_schema(schema)
    extract_document = getattr(client, "extract_document", None)
    if callable(extract_document):
        return _from_document_extraction(
            document,
            json_schema,
            client_extract=extract_document,
            session=session,
            instructions=instructions,
            postprocess=postprocess,
            prepare=prepare,
            accept_conflicts=accept_conflicts,
        )
    payloads = build_payloads(
        document,
        json_schema,
        max_query_chars=max_query_chars,
        instructions=instructions,
    )
    replies: list[AgentReply] = []
    parsed: list[Any] = []
    for payload in payloads:
        reply = client.plan(session, dump_query(payload), agent="inference")
        replies.append(reply)
        value = _parse_reply(reply)
        parsed.append(prepare(value) if prepare is not None else value)

    merged, conflicts = merge_values(parsed, list_paths=list_paths)
    if conflicts and not accept_conflicts:
        first = conflicts[0]
        path = str(first["path"])
        raise SchemaValidationError(f"{path}: chunks disagree", path=path, conflicts=conflicts)
    if conflicts and accept_conflicts:
        merged = _record_conflicts(merged, conflicts)
    if postprocess is not None:
        merged = postprocess(merged)
    validate_instance(merged, json_schema)
    return StructuredExtraction(
        document=document,
        data=merged,
        agent_responses=replies,
        validation=ValidationReport(valid=True, chunk_count=len(payloads), conflicts=conflicts),
    )


def _from_document_extraction(
    document: ExtractionResult,
    json_schema: Mapping[str, Any],
    *,
    client_extract: Callable[..., tuple[AgentReply, dict[str, Any]]],
    session: str | None,
    instructions: Sequence[str] | None,
    postprocess: Callable[[Any], Any] | None,
    prepare: Callable[[Any], Any] | None,
    accept_conflicts: bool,
) -> StructuredExtraction:
    reply, extracted = client_extract(
        document,
        json_schema,
        session=session,
        instructions=instructions,
    )
    value = extracted.get("data")
    merged = prepare(value) if prepare is not None else value
    conflicts = _helper_conflicts(extracted.get("conflicts"))
    if conflicts and not accept_conflicts:
        first = conflicts[0]
        path = str(first["path"])
        raise SchemaValidationError(f"{path}: chunks disagree", path=path, conflicts=conflicts)
    if conflicts and accept_conflicts and isinstance(merged, dict):
        merged = _record_conflicts(merged, conflicts)
    if postprocess is not None:
        merged = postprocess(merged)
    validate_instance(merged, json_schema)
    chunks = extracted.get("chunks")
    chunk_count = len(chunks) if isinstance(chunks, list) and chunks else 1
    return StructuredExtraction(
        document=document,
        data=merged,
        agent_responses=[reply],
        validation=ValidationReport(valid=True, chunk_count=chunk_count, conflicts=conflicts),
    )


def _helper_conflicts(value: Any) -> list[dict[str, Any]]:
    if not isinstance(value, list):
        return []
    conflicts: list[dict[str, Any]] = []
    for item in value:
        if not isinstance(item, dict):
            continue
        pointer = item.get("path")
        if not isinstance(pointer, str):
            continue
        conflicts.append(
            {
                "path": _pointer_path(pointer),
                "values": [item.get("existingValue"), item.get("newValue")],
            }
        )
    return conflicts


def _pointer_path(pointer: str) -> str:
    if not pointer.startswith("/"):
        return pointer
    parts = [part.replace("~1", "/").replace("~0", "~") for part in pointer.split("/")[1:]]
    return ".".join(parts)


def _record_conflicts(data: Any, conflicts: list[dict[str, Any]]) -> Any:
    """Keep the first value and list the disagreement on the appraisal."""

    if not isinstance(data, dict):
        return data
    result = dict(data)
    raw = result.get("validationMetadata")
    meta = dict(raw) if isinstance(raw, dict) else {}
    rows = meta.get("contradictions")
    recorded = [item for item in rows if isinstance(item, dict)] if isinstance(rows, list) else []
    for conflict in conflicts:
        recorded.append({"field": str(conflict["path"]), "values": list(conflict["values"])})
    meta["contradictions"] = recorded
    meta["hasContradictions"] = True
    result["validationMetadata"] = meta
    return result


def _parse_reply(reply: AgentReply) -> Any:
    try:
        return parse_output(reply.output)
    except json.JSONDecodeError as exc:
        raise AgentResponseError("Planner output is not valid JSON", output=reply.output) from exc
