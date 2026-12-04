"""Python adapter for the Evuedit ``plan`` WebSocket.

The frame contract matches ``@evaevilp/evuedit-client`` 0.2.2. ``plan`` sends
``{"type": "plan", "requestId", "query", "session?", "agent": "inference"}`` to
``/v1/agent`` and waits for ``plan.result`` or ``plan.error``. EvuPDF sends
only the inference agent. The bearer token is a client token. The official client also
accepts the admin credential as that bearer when no client token was supplied.
"""

from __future__ import annotations

import json
import os
from typing import Any, Protocol
from urllib.parse import urlsplit, urlunsplit
from uuid import uuid4

from evupdf.exceptions import AgentConfigurationError, AgentConnectionError, AgentResponseError
from evupdf.models.agent import AgentReply

_DEFAULT_TIMEOUT_SECONDS = 180.0
_AGENT = "inference"


class PlannerTransport(Protocol):
    """Send one planner frame and return the matching server frame."""

    def exchange(
        self,
        url: str,
        token: str,
        message: dict[str, Any],
        timeout: float,
    ) -> dict[str, Any]:
        """Return a ``plan.result`` or ``plan.error`` object."""


class EvueditClient:
    """Call the existing Evuedit planner. This client does not submit jobs."""

    def __init__(
        self,
        *,
        base_url: str,
        token: str,
        timeout: float = _DEFAULT_TIMEOUT_SECONDS,
        transport: PlannerTransport | None = None,
    ) -> None:
        if not base_url.strip():
            raise AgentConfigurationError("EVUEDIT_SERVER_URL is required")
        if not token.strip():
            raise AgentConfigurationError("An Evuedit client token is required")
        if timeout <= 0:
            raise AgentConfigurationError("timeout must be greater than zero")
        self._base_url = base_url.strip()
        self._token = token.strip()
        self._timeout = timeout
        self._transport = transport if transport is not None else WebSocketTransport()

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
        """Send ``query`` and return the raw planner text."""

        if not query.strip():
            raise AgentConfigurationError("query is required")
        if session is not None and not session.strip():
            raise AgentConfigurationError("session must be a non-empty string when provided")
        if agent not in {None, _AGENT}:
            raise AgentConfigurationError("EvuPDF uses the inference agent only")
        message: dict[str, Any] = {
            "type": "plan",
            "requestId": str(uuid4()),
            "query": query,
            "agent": _AGENT,
        }
        if session is not None:
            message["session"] = session
        frame = self._transport.exchange(
            agent_websocket_url(self._base_url),
            self._token,
            message,
            self._timeout,
        )
        return _reply(message["requestId"], frame)


def agent_websocket_url(base_url: str) -> str:
    """Return the ``/v1/agent`` WebSocket URL for an HTTP base URL."""

    parsed = urlsplit(base_url.strip())
    scheme = {"http": "ws", "https": "wss", "ws": "ws", "wss": "wss"}.get(parsed.scheme)
    host = parsed.hostname
    if scheme is None or host is None:
        raise AgentConfigurationError("EVUEDIT_SERVER_URL must be an http or https URL")
    if ":" in host:
        host = f"[{host}]"
    port = f":{parsed.port}" if parsed.port is not None else ""
    return urlunsplit((scheme, f"{host}{port}", "/v1/agent", "", ""))


def _names(value: Any) -> list[str]:
    if not isinstance(value, list):
        return []
    return [item for item in value if isinstance(item, str)]


def _objects(value: Any) -> list[dict[str, Any]]:
    if not isinstance(value, list):
        return []
    return [item for item in value if isinstance(item, dict)]


def _reply(request_id: str, frame: dict[str, Any]) -> AgentReply:
    kind = frame.get("type")
    if kind == "plan.error":
        detail = frame.get("error")
        message = detail if isinstance(detail, str) and detail else "Planner request failed"
        raise AgentResponseError(message)
    if kind != "plan.result":
        raise AgentResponseError("Planner returned an unrecognized response")
    output = frame.get("output")
    if not isinstance(output, str):
        raise AgentResponseError("Planner result did not include text output")
    return AgentReply(
        request_id=request_id,
        output=output,
        agents=_names(frame.get("agents")),
        steps=_objects(frame.get("steps")),
    )


class WebSocketTransport:
    """Speak the planner handshake with the ``websockets`` sync client."""

    def exchange(
        self,
        url: str,
        token: str,
        message: dict[str, Any],
        timeout: float,
    ) -> dict[str, Any]:
        from websockets.exceptions import ConnectionClosed, InvalidStatus
        from websockets.sync.client import connect

        request_id = message["requestId"]
        try:
            with connect(
                url,
                additional_headers={"Authorization": f"Bearer {token}"},
                open_timeout=timeout,
                close_timeout=5,
                proxy=None,
            ) as socket:
                socket.send(json.dumps(message))
                while True:
                    raw = socket.recv(timeout=timeout)
                    frame = _frame(raw)
                    if frame.get("requestId") not in {None, request_id}:
                        continue
                    if frame.get("type") in {"plan.result", "plan.error"}:
                        return frame
        except TimeoutError as exc:
            raise AgentConnectionError("Planner request timed out") from exc
        except InvalidStatus as exc:
            raise AgentConnectionError(
                f"Planner connection failed with HTTP {exc.response.status_code}"
            ) from exc
        except ConnectionClosed as exc:
            raise AgentConnectionError("Planner connection closed before a result") from exc
        except OSError as exc:
            raise AgentConnectionError("Planner connection failed") from exc
        raise AgentConnectionError("Planner connection closed before a result")


def _frame(raw: str | bytes) -> dict[str, Any]:
    text = raw.decode("utf-8") if isinstance(raw, bytes) else raw
    try:
        frame = json.loads(text)
    except json.JSONDecodeError as exc:
        raise AgentResponseError("Server returned an invalid planner response") from exc
    if not isinstance(frame, dict):
        raise AgentResponseError("Server returned an invalid planner response")
    return frame
