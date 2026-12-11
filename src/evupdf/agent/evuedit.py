"""Adapter over the published ``evuedit-client`` package.

``plan(query, agent="inference")`` returns a suggestion. When that suggestion
is the ``evuinference`` ``generate_text`` capability, EvuPDF submits that one
job with no file upload, waits for it, and reads the text file it writes.
Image and video modules are not submitted.
"""

from __future__ import annotations

import io
import json
import os
import zipfile
from collections.abc import Mapping, Sequence
from typing import Any, NoReturn, Protocol, cast
from urllib.parse import urlsplit

from evupdf.exceptions import AgentConfigurationError, AgentConnectionError, AgentResponseError
from evupdf.models.agent import AgentReply
from evupdf.models.extraction import ExtractionResult

_DEFAULT_TIMEOUT_SECONDS = 180.0
_JOB_TIMEOUT_SECONDS = 600.0
_AGENT = "inference"
_TEXT_MODULE = "evuinference"
_TEXT_CAPABILITY = "generate_text"
_TOOL_QUERY = (
    "Select the evuinference generate_text tool for structured extraction. "
    "Do not include document text in this plan."
)


class _PlanClient(Protocol):
    """The ``plan`` method on ``evuedit_client.EvueditClient``."""

    def plan(
        self,
        query: str,
        *,
        session: str | None = None,
        agent: str | None = None,
        timeout: float = 180.0,
    ) -> dict[str, Any]:
        """Return the planner result object."""


class EvueditClient:
    """Call ``evuedit-client`` and run a suggested text-generation job."""

    def __init__(
        self,
        *,
        base_url: str,
        token: str,
        timeout: float = _DEFAULT_TIMEOUT_SECONDS,
        client: _PlanClient | None = None,
    ) -> None:
        if timeout <= 0:
            raise AgentConfigurationError("timeout must be greater than zero")
        cleaned = token.strip()
        if not cleaned:
            raise AgentConfigurationError("An Evuedit client token is required")
        self.base_url = planner_base_url(base_url)
        self._token = cleaned
        self._timeout = timeout
        self._client = client

    @classmethod
    def from_env(cls) -> EvueditClient:
        """Build a client from the process environment.

        ``EVUEDIT_CLIENT_TOKEN`` is the bearer. ``EVUEDIT_SERVER_TOKEN`` is
        used only when the client token is absent, matching a caller who
        stored the issued token under that name.
        """

        base_url = os.environ.get("EVUEDIT_SERVER_URL", "")
        token = os.environ.get("EVUEDIT_CLIENT_TOKEN", "").strip()
        if not token:
            token = os.environ.get("EVUEDIT_SERVER_TOKEN", "")
        if not base_url.strip() or not token.strip():
            raise AgentConfigurationError(
                "Set EVUEDIT_SERVER_URL and EVUEDIT_CLIENT_TOKEN before structured extraction."
            )
        return cls(base_url=base_url, token=token)

    def plan(self, session: str | None, query: str, *, agent: str | None = None) -> AgentReply:
        """Send ``query`` to the inference agent and return its text."""

        if not query.strip():
            raise AgentConfigurationError("query is required")
        if session is not None and not session.strip():
            raise AgentConfigurationError("session must be a non-empty string when provided")
        if agent not in {None, _AGENT}:
            raise AgentConfigurationError("EvuPDF uses the inference agent only")
        planned = self._call(
            lambda: self._connection().plan(
                query,
                session=session,
                agent=_AGENT,
                timeout=self._timeout,
            )
        )
        if not isinstance(planned, dict):
            raise AgentResponseError("Planner result did not include text output")
        result: dict[str, Any] = planned
        arguments = _text_job_arguments(result)
        if arguments is not None:
            result = {**result, "output": self._generate_text(arguments)}
        return _reply(result)

    def extract_document(
        self,
        document: ExtractionResult,
        schema: Mapping[str, Any],
        *,
        session: str | None = None,
        instructions: Sequence[str] | None = None,
    ) -> tuple[AgentReply, dict[str, Any]]:
        """Select the text tool with a short plan, then extract the pages.

        ``plan`` receives only the tool-selection query. Page text is passed to
        ``extract_structured_pages``, which chunks it under the server prompt
        limit and merges the chunk data.
        """

        connection = self._connection()
        planned = self._call(
            lambda: connection.plan(
                _TOOL_QUERY,
                session=session,
                agent=_AGENT,
                timeout=self._timeout,
            )
        )
        if not isinstance(planned, dict):
            raise AgentResponseError("Planner result did not include text output")
        result: dict[str, Any] = planned
        _require_text_tool(result)
        extract = getattr(connection, "extract_structured_pages", None)
        if extract is None:
            raise AgentResponseError("The Evuedit client cannot extract document pages")
        pages = [
            {"page": page.page_number, "text": page.text}
            for page in document.pages
            if page.text.strip()
        ]
        try:
            extracted = extract(
                pages,
                _schema_for_extraction(schema, instructions),
                job_timeout=_JOB_TIMEOUT_SECONDS,
            )
        except TimeoutError as exc:
            message = _connection_message(exc, self._token, timed_out=True)
            raise AgentConnectionError(message) from exc
        except OSError as exc:
            raise AgentConnectionError(_connection_message(exc, self._token)) from exc
        except (RuntimeError, ValueError) as exc:
            raise AgentResponseError(_public_detail(exc, self._token)) from exc
        if not isinstance(extracted, dict) or not isinstance(extracted.get("data"), dict):
            raise AgentResponseError("Document extraction did not return structured data")
        return _reply(result), extracted

    def _call(self, action: Any) -> Any:
        try:
            return action()
        except TimeoutError as exc:
            message = _connection_message(exc, self._token, timed_out=True)
            raise AgentConnectionError(message) from exc
        except OSError as exc:
            raise AgentConnectionError(_connection_message(exc, self._token)) from exc
        except Exception as exc:
            _raise_published(exc, self._token)

    def _generate_text(self, arguments: dict[str, Any]) -> str:
        connection = self._connection()
        submit = getattr(connection, "submit_job", None)
        if submit is None:
            raise AgentResponseError("The Evuedit client cannot submit the inference text job")
        job = self._call(lambda: submit(_TEXT_MODULE, options=arguments))
        snapshot = self._call(lambda: job.wait(poll_interval=1, timeout=_JOB_TIMEOUT_SECONDS))
        state = snapshot.get("state") if isinstance(snapshot, dict) else None
        if state != "succeeded":
            detail = ""
            if isinstance(snapshot, dict) and isinstance(snapshot.get("error"), str):
                detail = snapshot["error"].replace(self._token, "").strip()
            message = detail or f"Inference job ended as {state or 'unknown'}"
            raise AgentResponseError(message)
        payload = self._call(lambda: job.download_result(timeout=_JOB_TIMEOUT_SECONDS))
        return _text_payload(payload)

    def _connection(self) -> _PlanClient:
        if self._client is not None:
            return self._client
        return _published_client(self.base_url, self._token, self._timeout)


def planner_base_url(base_url: str) -> str:
    """Return the HTTP origin passed to ``evuedit-client``, without userinfo."""

    parsed = urlsplit(base_url.strip())
    host = parsed.hostname
    if parsed.scheme not in {"http", "https"} or host is None:
        raise AgentConfigurationError("EVUEDIT_SERVER_URL must be an http or https URL")
    if ":" in host:
        host = f"[{host}]"
    port = f":{parsed.port}" if parsed.port is not None else ""
    return f"{parsed.scheme}://{host}{port}"


def _published_client(base_url: str, token: str, timeout: float) -> _PlanClient:
    from evuedit_client import EvueditClient as PublishedEvueditClient

    published = PublishedEvueditClient(base_url=base_url, token=token, timeout=timeout)
    return cast(_PlanClient, published)


def _require_text_tool(result: dict[str, Any]) -> None:
    steps = result.get("steps")
    if not isinstance(steps, list) or not steps:
        return
    if _text_job_arguments(result) is None:
        raise AgentResponseError("The plan did not select the inference text tool")


def _schema_for_extraction(
    schema: Mapping[str, Any],
    instructions: Sequence[str] | None,
) -> dict[str, Any]:
    described = dict(schema)
    if instructions:
        described["description"] = " ".join(instructions)
    return described


def _text_job_arguments(result: dict[str, Any]) -> dict[str, Any] | None:
    for step in _objects(result.get("steps")):
        if step.get("module") != _TEXT_MODULE:
            continue
        arguments = step.get("arguments")
        if isinstance(arguments, dict) and arguments.get("capability") == _TEXT_CAPABILITY:
            return arguments
    output = result.get("output")
    if not isinstance(output, str) or _TEXT_MODULE not in output:
        return None
    found = _first_object(output)
    if found is not None and found.get("capability") == _TEXT_CAPABILITY:
        return found
    return None


def _first_object(text: str) -> dict[str, Any] | None:
    decoder = json.JSONDecoder()
    for index, character in enumerate(text):
        if character != "{":
            continue
        try:
            value, _end = decoder.raw_decode(text, index)
        except json.JSONDecodeError:
            continue
        if isinstance(value, dict):
            return value
    return None


def _text_payload(payload: Any) -> str:
    if isinstance(payload, str):
        return payload
    if not isinstance(payload, (bytes, bytearray)):
        raise AgentResponseError("Inference job did not return text")
    data = bytes(payload)
    if data.startswith(b"PK"):
        return _zip_text(data)
    return data.decode("utf-8")


def _zip_text(data: bytes) -> str:
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        names = [name for name in archive.namelist() if name.endswith((".txt", ".json"))]
        chosen = names[0] if names else next(iter(archive.namelist()), "")
        if not chosen:
            raise AgentResponseError("Inference job returned an empty archive")
        return archive.read(chosen).decode("utf-8")


def _names(value: Any) -> list[str]:
    if not isinstance(value, list):
        return []
    return [item for item in value if isinstance(item, str)]


def _objects(value: Any) -> list[dict[str, Any]]:
    if not isinstance(value, list):
        return []
    return [item for item in value if isinstance(item, dict)]


def _reply(result: dict[str, Any]) -> AgentReply:
    request_id = result.get("requestId")
    output = result.get("output")
    if not isinstance(request_id, str) or not request_id:
        raise AgentResponseError("Planner result did not include a request id")
    if not isinstance(output, str):
        raise AgentResponseError("Planner result did not include text output")
    return AgentReply(
        request_id=request_id,
        output=output,
        agents=_names(result.get("agents")),
        steps=_objects(result.get("steps")),
    )


def _public_detail(exc: BaseException, token: str) -> str:
    detail = " ".join(str(exc).split()).replace(token, "").strip(" :")
    if len(detail) > 240:
        detail = detail[:240].rstrip()
    return detail


def _connection_message(exc: BaseException, token: str, *, timed_out: bool = False) -> str:
    prefix = "Planner request timed out" if timed_out else "Planner connection failed"
    detail = _public_detail(exc, token)
    if not detail or detail == prefix:
        return prefix
    return f"{prefix}: {detail}"


def _raise_published(exc: Exception, token: str) -> NoReturn:
    from evuedit_client import EvueditAPIError

    if isinstance(exc, EvueditAPIError):
        message = _public_detail(exc, token) or "Planner request failed"
        if getattr(exc, "code", None) == "plan_error":
            raise AgentResponseError(message) from exc
        raise AgentConnectionError(_connection_message(exc, token)) from exc
    raise AgentConnectionError(_connection_message(exc, token)) from exc
