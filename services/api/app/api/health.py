"""Health and readiness endpoints (B03, TDD section 5, SAD section 2).

`/health/live` answers as long as the process is running. `/health/ready`
answers 503 unless every dependency is usable:

* the database accepts a query;
* the schema is at the revision named by `PARCELPROOF_EXPECTED_SCHEMA_REVISION`
  (unenforced while that setting is empty, which is the case until B04 ships
  migrations).
"""

from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field

from app.api.errors import ErrorEnvelope
from app.config import Settings
from app.db.engine import Database
from app.observability.trace import current_trace_id, generate_trace_id

router = APIRouter(tags=["health"])

CheckStatus = Literal["ok", "unavailable", "unknown", "not_enforced", "outdated"]


class LiveResponse(BaseModel):
    """The process is up."""

    status: Literal["ok"] = "ok"
    service: str = Field(description="Service name.")
    version: str = Field(description="Running application version.")


class ComponentCheck(BaseModel):
    """One dependency's state."""

    status: CheckStatus
    latency_ms: float | None = None
    revision: str | None = None
    expected: str | None = None


class ReadinessChecks(BaseModel):
    """Every dependency readiness evaluates."""

    model_config = ConfigDict(populate_by_name=True)

    database: ComponentCheck
    # `schema` is the contract key, but it shadows a deprecated BaseModel
    # attribute, so the Python attribute carries a suffix and the alias wins.
    schema_state: ComponentCheck = Field(alias="schema", serialization_alias="schema")


class ReadyResponse(BaseModel):
    """Every dependency is usable."""

    status: Literal["ready"] = "ready"
    checks: ReadinessChecks


def _trace_id(request: Request) -> str:
    return getattr(request.state, "trace_id", None) or current_trace_id() or generate_trace_id()


def _not_ready(request: Request, code: str, message: str, checks: ReadinessChecks) -> JSONResponse:
    """A 503 that keeps the envelope keys and adds the check detail."""
    body = {
        "code": code,
        "message": message,
        "trace_id": _trace_id(request),
        "status": "not_ready",
        "checks": checks.model_dump(by_alias=True),
    }
    return JSONResponse(status_code=503, content=body)


@router.get(
    "/health/live",
    response_model=LiveResponse,
    summary="Liveness probe",
    description="Returns 200 while the application process is running. Touches no dependency.",
)
def live(request: Request) -> LiveResponse:
    settings: Settings = request.app.state.settings
    return LiveResponse(service=settings.service_name, version=settings.version)


@router.get(
    "/health/ready",
    response_model=ReadyResponse,
    responses={
        503: {
            "model": ErrorEnvelope,
            "description": "A dependency is unavailable; `checks` explains which one.",
        }
    },
    summary="Readiness probe",
    description=(
        "Returns 200 only when the database answers and the schema matches the expected "
        "revision. Returns 503 with the usual error envelope plus a `checks` object otherwise."
    ),
)
def ready(request: Request) -> ReadyResponse | JSONResponse:
    settings: Settings = request.app.state.settings
    database: Database = request.app.state.database
    expected = settings.expected_schema_revision

    probe = database.ping()
    if not probe.ok:
        checks = ReadinessChecks(
            database=ComponentCheck(status="unavailable"),
            schema_state=ComponentCheck(status="unknown", expected=expected),
        )
        return _not_ready(request, "DEPENDENCY_UNAVAILABLE", "The database is unavailable.", checks)

    database_check = ComponentCheck(status="ok", latency_ms=probe.latency_ms)

    if expected is None:
        schema_check = ComponentCheck(status="not_enforced", revision=database.schema_revision(), expected=None)
        return ReadyResponse(checks=ReadinessChecks(database=database_check, schema_state=schema_check))

    current = database.schema_revision()
    if current == expected:
        schema_check = ComponentCheck(status="ok", revision=current, expected=expected)
        return ReadyResponse(checks=ReadinessChecks(database=database_check, schema_state=schema_check))

    checks = ReadinessChecks(
        database=database_check,
        schema_state=ComponentCheck(status="outdated", revision=current, expected=expected),
    )
    return _not_ready(
        request,
        "SCHEMA_REVISION_MISMATCH",
        "The database schema is not at the expected revision.",
        checks,
    )
