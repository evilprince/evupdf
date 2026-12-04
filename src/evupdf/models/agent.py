"""Validated structured extraction returned beside the raw PDF result."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from evupdf.models.extraction import ExtractionResult


class AgentReply(BaseModel):
    """One planner response. The text is the raw ``output`` field.

    ``agents`` and ``steps`` are present when Evuedit 0.2.2 returns them.
    Structured extraction still reads ``output``.
    """

    model_config = ConfigDict(extra="forbid", frozen=True)

    request_id: str
    output: str
    agents: list[str] = Field(default_factory=list)
    steps: list[dict[str, Any]] = Field(default_factory=list)


class ValidationReport(BaseModel):
    """Validation outcome for a structured extraction that was accepted."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    valid: bool
    chunk_count: int = Field(ge=1)
    conflicts: list[dict[str, Any]] = Field(default_factory=list)


class StructuredExtraction(BaseModel):
    """Raw extraction plus schema-validated data from the Evuedit planner.

    ``document`` is the local extraction. ``data`` is the merged agent
    output after it matched the caller schema. ``agent_responses`` keeps
    each raw planner reply in chunk order.
    """

    model_config = ConfigDict(extra="forbid", frozen=True)

    document: ExtractionResult
    data: Any
    agent_responses: list[AgentReply]
    validation: ValidationReport
