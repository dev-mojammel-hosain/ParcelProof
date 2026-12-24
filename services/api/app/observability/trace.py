"""Request correlation (B03).

Every request carries a trace ID: either the validated inbound `X-Trace-ID`
(or `X-Request-ID`), or a freshly generated one. The ID is

* stored in a `ContextVar` so log lines and error bodies can read it,
* echoed on the response as `X-Trace-ID`,
* logged once per request with method, path, status and duration.

Only the path is logged: the query string can carry data, so it is dropped.
"""

from __future__ import annotations

import logging
import re
import time
import uuid
from contextvars import ContextVar
from typing import TYPE_CHECKING

from starlette.datastructures import Headers, MutableHeaders

if TYPE_CHECKING:  # pragma: no cover - typing only
    from starlette.types import ASGIApp, Message, Receive, Scope, Send

TRACE_ID_HEADER = "X-Trace-ID"
FALLBACK_REQUEST_HEADER = "X-Request-ID"

#: 8-64 characters from a conservative set: survives logs, shells and URLs.
TRACE_ID_PATTERN = re.compile(r"[A-Za-z0-9._:-]{8,64}")

trace_id_var: ContextVar[str | None] = ContextVar("parcelproof_trace_id", default=None)

_logger = logging.getLogger("parcelproof.api.request")


def generate_trace_id() -> str:
    """A new trace ID (32 lowercase hex characters)."""
    return uuid.uuid4().hex


def is_valid_trace_id(value: object) -> bool:
    """True when the value is safe to adopt as a trace ID."""
    return isinstance(value, str) and TRACE_ID_PATTERN.fullmatch(value) is not None


def resolve_trace_id(incoming: object) -> str:
    """Adopt a valid inbound ID, otherwise generate one."""
    return incoming if is_valid_trace_id(incoming) else generate_trace_id()


def current_trace_id() -> str | None:
    """The trace ID of the request being handled, if any."""
    return trace_id_var.get()


class TraceMiddleware:
    """Bind a trace ID to the request and echo it on the response."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        headers = Headers(scope=scope)
        incoming = headers.get(TRACE_ID_HEADER.lower()) or headers.get(FALLBACK_REQUEST_HEADER.lower())
        trace_id = resolve_trace_id(incoming)

        scope.setdefault("state", {})["trace_id"] = trace_id
        token = trace_id_var.set(trace_id)
        started = time.perf_counter()
        status_code = 500

        async def send_with_trace_id(message: Message) -> None:
            nonlocal status_code
            if message["type"] == "http.response.start":
                status_code = message["status"]
                MutableHeaders(scope=message)[TRACE_ID_HEADER] = trace_id
            await send(message)

        try:
            await self.app(scope, receive, send_with_trace_id)
        finally:
            _logger.info(
                "request",
                extra={
                    "method": scope.get("method"),
                    "path": scope.get("path"),
                    "status": status_code,
                    "duration_ms": round((time.perf_counter() - started) * 1000, 3),
                },
            )
            trace_id_var.reset(token)
