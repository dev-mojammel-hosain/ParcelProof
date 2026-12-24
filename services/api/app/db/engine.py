"""Database connectivity and schema probing (B03).

B03 proves only that the application can reach PostgreSQL and read the
migration revision. It creates nothing; B04 owns the schema.

Failure detail is reduced to a small set of stable slugs. A driver message can
contain the host, the port and occasionally the DSN, so it is never returned and
never logged.
"""

from __future__ import annotations

import time
from dataclasses import dataclass

from sqlalchemy import Engine, create_engine, text
from sqlalchemy.exc import SQLAlchemyError

from app.config import Settings

#: Where Alembic will record the applied revision. `app` is readable by the
#: runtime identity through the default privileges set in B02.
REVISION_TABLE = "app.alembic_version"

#: A table name cannot be a bound parameter, so the statement is written out in
#: full instead of interpolated: the query is then a literal, not construction.
_REVISION_QUERY = "SELECT version_num FROM app.alembic_version"

#: Exception class names mapped to stable, non-revealing reasons.
_REASONS: dict[str, str] = {
    "OperationalError": "connection_failed",
    "InterfaceError": "connection_failed",
    "InternalError": "server_error",
    "TimeoutError": "timeout",
    "ConnectionRefusedError": "connection_refused",
    "gaierror": "host_unresolved",
}


@dataclass(frozen=True)
class DatabaseProbe:
    """The outcome of a connectivity check."""

    ok: bool
    latency_ms: float
    revision: str | None = None
    reason: str | None = None


def _reason(error: BaseException) -> str:
    """A stable slug for a driver failure. Never the driver's own message."""
    cause = getattr(error, "orig", None) or error
    for candidate in (cause, error):
        reason = _REASONS.get(type(candidate).__name__)
        if reason:
            return reason
    return "unavailable"


class Database:
    """A small pool plus the two probes readiness needs."""

    def __init__(self, settings: Settings, engine: Engine | None = None) -> None:
        self._settings = settings
        self._engine: Engine = engine or create_engine(
            settings.database_url(),
            pool_pre_ping=True,
            pool_size=2,
            max_overflow=2,
            pool_timeout=5,
            connect_args={
                "connect_timeout": settings.db_connect_timeout_seconds,
                "application_name": settings.service_name,
            },
        )
        self.disposed = False

    @property
    def engine(self) -> Engine:
        return self._engine

    def ping(self) -> DatabaseProbe:
        """`SELECT 1`, timed. Never raises."""
        started = time.perf_counter()
        try:
            with self._engine.connect() as connection:
                connection.execute(text("SELECT 1"))
        except SQLAlchemyError as error:
            latency_ms = round((time.perf_counter() - started) * 1000, 3)
            return DatabaseProbe(ok=False, latency_ms=latency_ms, reason=_reason(error))
        latency_ms = round((time.perf_counter() - started) * 1000, 3)
        return DatabaseProbe(ok=True, latency_ms=latency_ms)

    def schema_revision(self) -> str | None:
        """The applied revision, or `None` when the table is absent or empty."""
        try:
            with self._engine.connect() as connection:
                row = connection.execute(text(_REVISION_QUERY)).first()
        except SQLAlchemyError:
            # Missing table or missing privilege: both mean "not migrated".
            return None
        return str(row[0]) if row and row[0] is not None else None

    def dispose(self) -> None:
        """Close the pool. Safe to call more than once."""
        if self.disposed:
            return
        self._engine.dispose()
        self.disposed = True
