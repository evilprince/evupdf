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
) -> StructuredExtraction:
    """Validate ``schema``, query the planner, and merge chunk results."""

    if session is not None and not session.strip():
        raise AgentConfigurationError("session must be a non-empty string when provided")
    if max_query_chars < 1:
        raise AgentConfigurationError("max_query_chars must be positive")

    json_schema = normalize_schema(schema)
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
        parsed.append(_parse_reply(reply))

    merged, conflicts = merge_values(parsed, list_paths=list_paths)
    if conflicts:
        first = conflicts[0]
        path = str(first["path"])
        raise SchemaValidationError(f"{path}: chunks disagree", path=path, conflicts=conflicts)
    if postprocess is not None:
        merged = postprocess(merged)
    validate_instance(merged, json_schema)
    return StructuredExtraction(
        document=document,
        data=merged,
        agent_responses=replies,
        validation=ValidationReport(valid=True, chunk_count=len(payloads), conflicts=[]),
    )


def _parse_reply(reply: AgentReply) -> Any:
    try:
        return parse_output(reply.output)
    except json.JSONDecodeError as exc:
        raise AgentResponseError("Planner output is not valid JSON", output=reply.output) from exc
