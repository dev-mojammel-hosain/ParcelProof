"""The error envelope and its handlers (B03, TDD §5).

Every error response has the same shape::

    {"code": "NOT_FOUND", "message": "...", "trace_id": "..."}

`code` is stable and safe to branch on; `message` is a fixed explanation;
`trace_id` matches the `X-Trace-ID` response header. Driver text, stack traces,
request bodies and submitted values never reach the client.

A 422 adds `errors`, a list of `{loc, type, msg}`. Pydantic's raw error also
carries the offending input, which is deliberately dropped.
"""

from __future__ import annotations

import logging
from typing import Any, NamedTuple

from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field
from starlette.exceptions import HTTPException as StarletteHTTPException
from starlette.requests import Request

from app.observability.trace import TRACE_ID_HEADER, current_trace_id, generate_trace_id

_logger = logging.getLogger("parcelproof.api.error")


class ErrorSpec(NamedTuple):
    """A stable code and its fixed, safe explanation."""

    code: str
    message: str


#: One entry per HTTP status the API may return.
ERROR_CODES: dict[int, ErrorSpec] = {
    400: ErrorSpec("BAD_REQUEST", "The request could not be understood."),
    401: ErrorSpec("UNAUTHENTICATED", "Authentication is required."),
    403: ErrorSpec("FORBIDDEN", "This action is not permitted."),
    404: ErrorSpec("NOT_FOUND", "The requested resource does not exist."),
    405: ErrorSpec("METHOD_NOT_ALLOWED", "The method is not allowed for this resource."),
    409: ErrorSpec("CONFLICT", "The request conflicts with the current state."),
    410: ErrorSpec("EXPIRED", "The requested resource has expired."),
    413: ErrorSpec("PAYLOAD_TOO_LARGE", "The request body is too large."),
    415: ErrorSpec("UNSUPPORTED_MEDIA_TYPE", "The request media type is not supported."),
    422: ErrorSpec("VALIDATION_FAILED", "The request could not be validated."),
    500: ErrorSpec("INTERNAL_ERROR", "An unexpected error occurred."),
    503: ErrorSpec("DEPENDENCY_UNAVAILABLE", "A required dependency is unavailable."),
}

#: Codes that are not a plain mapping from a status.
EXTRA_CODES: dict[str, ErrorSpec] = {
    "SCHEMA_REVISION_MISMATCH": ErrorSpec(
        "SCHEMA_REVISION_MISMATCH",
        "The database schema is not at the expected revision.",
    ),
}


class ErrorEnvelope(BaseModel):
    """The documented error shape."""

    code: str = Field(description="Stable machine-readable code.")
    message: str = Field(description="Fixed, safe explanation.")
    trace_id: str = Field(description="Correlation ID, also sent as X-Trace-ID.")


class ValidationDetail(BaseModel):
    """One validation problem, without the submitted value."""

    loc: list[str | int]
    type: str
    msg: str


class ValidationEnvelope(ErrorEnvelope):
    """422 adds a list of problems."""

    errors: list[ValidationDetail]


class ApiError(Exception):
    """Raise to return a specific status and code."""

    def __init__(
        self,
        status_code: int,
        *,
        code: str | None = None,
        message: str | None = None,
        errors: list[ValidationDetail] | None = None,
    ) -> None:
        spec = ERROR_CODES.get(status_code, ErrorSpec("HTTP_ERROR", "The request failed."))
        self.status_code = status_code
        self.code = code or spec.code
        self.message = message or spec.message
        self.errors = errors
        super().__init__(self.code)


def trace_id_for(request: Request) -> str:
    """The trace ID bound to this request, generating one if needed."""
    from_request = getattr(request.state, "trace_id", None)
    return from_request or current_trace_id() or generate_trace_id()


def _body(
    code: str,
    message: str,
    trace_id: str,
    errors: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    payload: dict[str, Any] = {"code": code, "message": message, "trace_id": trace_id}
    if errors is not None:
        payload["errors"] = errors
    return payload


async def api_error_handler(request: Request, exc: ApiError) -> JSONResponse:
    trace_id = trace_id_for(request)
    errors = [detail.model_dump() for detail in exc.errors] if exc.errors else None
    _logger.warning("api_error", extra={"code": exc.code, "status": exc.status_code, "path": request.url.path})
    return JSONResponse(status_code=exc.status_code, content=_body(exc.code, exc.message, trace_id, errors))


async def http_exception_handler(request: Request, exc: StarletteHTTPException) -> JSONResponse:
    spec = ERROR_CODES.get(exc.status_code, ErrorSpec("HTTP_ERROR", "The request failed."))
    trace_id = trace_id_for(request)
    headers = {"Allow": exc.headers["Allow"]} if exc.headers and "Allow" in exc.headers else None
    return JSONResponse(
        status_code=exc.status_code,
        content=_body(spec.code, spec.message, trace_id),
        headers=headers,
    )


async def validation_exception_handler(request: Request, exc: RequestValidationError) -> JSONResponse:
    trace_id = trace_id_for(request)
    details = [
        ValidationDetail(
            loc=[part if isinstance(part, int) else str(part) for part in (error.get("loc") or ())],
            type=str(error.get("type", "invalid")),
            msg=str(error.get("msg", "Invalid value.")),
        )
        for error in exc.errors()
    ]
    spec = ERROR_CODES[422]
    return JSONResponse(
        status_code=422,
        content=_body(spec.code, spec.message, trace_id, [detail.model_dump() for detail in details]),
    )


async def unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    trace_id = trace_id_for(request)
    # The type and trace ID are enough to find the stack trace in the logs; the
    # message may embed a connection string, so it is not logged either.
    _logger.error(
        "unhandled_exception",
        extra={"path": request.url.path, "exception_type": type(exc).__name__},
    )
    spec = ERROR_CODES[500]
    # ServerErrorMiddleware is outermost, so this response never passes through
    # TraceMiddleware: the header is set here to keep body and header aligned.
    return JSONResponse(
        status_code=500,
        content=_body(spec.code, spec.message, trace_id),
        headers={TRACE_ID_HEADER: trace_id},
    )


def install_error_handlers(app: FastAPI) -> None:
    """Register the handlers so every failure has one shape."""
    app.add_exception_handler(ApiError, api_error_handler)  # type: ignore[arg-type]
    app.add_exception_handler(StarletteHTTPException, http_exception_handler)  # type: ignore[arg-type]
    app.add_exception_handler(RequestValidationError, validation_exception_handler)  # type: ignore[arg-type]
    app.add_exception_handler(Exception, unhandled_exception_handler)


def contract_document() -> dict[str, Any]:
    """The error/reason-code contract, exported to `contracts/`."""
    rows = [
        {
            "code": spec.code,
            "default_message": spec.message,
            "http_status": status,
        }
        for status, spec in ERROR_CODES.items()
    ]
    rows.extend(
        {"code": spec.code, "default_message": spec.message, "http_status": 503} for spec in EXTRA_CODES.values()
    )
    rows.sort(key=lambda row: row["code"])
    return {
        "schema_version": 1,
        "source": "services/api/app/api/errors.py",
        "note": (
            "Transport-level codes emitted by the API error envelope. Business reason codes "
            "(TDD §4) are enumerated when the reconciliation rules land in B12/B13."
        ),
        "error_codes": rows,
        "reason_codes": [],
        "code_count": len(rows),
    }
