"""Operational tables: jobs, commands, audit, incidents, retention (B04).

`jobs` is the queue (no broker; ARCHITECTURE_REVIEW section 7), `commands` is the
idempotency record, `audit` is the ordered append-only history, and `incidents`
plus `retention_runs` carry the operational trail. An audit row is written inside
the transaction it describes, including for a rejected command (TDD section 7).
"""

from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Text,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.dialects.postgresql import UUID as PgUUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import SCHEMA, Base, created_at, enum_check, non_empty, updated_at, uuid_pk

JOB_KINDS = ("calc", "inquiry", "import_chunk", "sweep")
JOB_STATES = ("pending", "leased", "done", "failed", "quarantined", "cancelled")
ACTOR_KINDS = ("user", "service")
COMMAND_STATES = ("in_progress", "succeeded", "failed", "rejected")
INCIDENT_SEVERITIES = ("info", "warning", "error")
RETENTION_STATUSES = ("running", "completed", "blocked", "failed")


class Job(Base):
    """A durable unit of work, claimed with `SKIP LOCKED` (TDD section 7)."""

    __tablename__ = "jobs"

    id: Mapped[uuid.UUID] = uuid_pk()
    merchant_id: Mapped[uuid.UUID] = mapped_column(
        PgUUID(as_uuid=True), ForeignKey(f"{SCHEMA}.merchants.id"), nullable=False
    )
    job_key: Mapped[str] = mapped_column(Text, nullable=False)
    kind: Mapped[str] = mapped_column(Text, nullable=False)
    case_id: Mapped[uuid.UUID | None] = mapped_column(PgUUID(as_uuid=True), nullable=True)
    draft_id: Mapped[uuid.UUID | None] = mapped_column(PgUUID(as_uuid=True), nullable=True)
    action_id: Mapped[uuid.UUID | None] = mapped_column(PgUUID(as_uuid=True), nullable=True)
    import_id: Mapped[uuid.UUID | None] = mapped_column(PgUUID(as_uuid=True), nullable=True)
    attempt: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    max_attempts: Mapped[int] = mapped_column(Integer, nullable=False, server_default="4")
    due_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())
    lease_token: Mapped[uuid.UUID | None] = mapped_column(PgUUID(as_uuid=True), nullable=True)
    lease_expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    state: Mapped[str] = mapped_column(Text, nullable=False, server_default="pending")
    last_error: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = created_at()
    updated_at: Mapped[datetime] = updated_at()

    __table_args__ = (
        enum_check("kind", JOB_KINDS),
        enum_check("state", JOB_STATES),
        non_empty("job_key"),
        CheckConstraint("attempt >= 0", name="attempt_non_negative"),
        CheckConstraint("max_attempts >= 1", name="max_attempts_positive"),
        CheckConstraint("attempt <= max_attempts", name="attempt_within_budget"),
        # A leased job must carry what a worker needs to prove its claim.
        CheckConstraint(
            "state <> 'leased' OR (lease_token IS NOT NULL AND lease_expires_at IS NOT NULL)",
            name="leased_has_lease",
        ),
        CheckConstraint(
            "state = 'leased' OR (lease_token IS NULL AND lease_expires_at IS NULL)",
            name="lease_only_when_leased",
        ),
        # TDD section 3: unique job key.
        UniqueConstraint("merchant_id", "job_key", name="uq_jobs_merchant_key"),
        Index("ix_jobs_pending_due", "merchant_id", "due_at", postgresql_where=text("state = 'pending'")),
        Index("ix_jobs_lease_expiry", "lease_expires_at", postgresql_where=text("state = 'leased'")),
        Index("ix_jobs_case", "merchant_id", "case_id", "state"),
    )


class Command(Base):
    """An idempotency record for one mutating command (AGENTS section 4).

    The same key with a different request digest is a 409, so the digest is part
    of the record rather than recomputed later.
    """

    __tablename__ = "commands"

    id: Mapped[uuid.UUID] = uuid_pk()
    merchant_id: Mapped[uuid.UUID] = mapped_column(
        PgUUID(as_uuid=True), ForeignKey(f"{SCHEMA}.merchants.id"), nullable=False
    )
    actor_kind: Mapped[str] = mapped_column(Text, nullable=False)
    actor_id: Mapped[uuid.UUID] = mapped_column(PgUUID(as_uuid=True), nullable=False)
    operation: Mapped[str] = mapped_column(Text, nullable=False)
    idempotency_key: Mapped[str] = mapped_column(Text, nullable=False)
    request_digest: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(Text, nullable=False, server_default="in_progress")
    result_kind: Mapped[str | None] = mapped_column(Text, nullable=True)
    result_ref: Mapped[uuid.UUID | None] = mapped_column(PgUUID(as_uuid=True), nullable=True)
    created_at: Mapped[datetime] = created_at()
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    __table_args__ = (
        enum_check("actor_kind", ACTOR_KINDS),
        enum_check("status", COMMAND_STATES),
        non_empty("operation"),
        non_empty("idempotency_key"),
        # TDD section 3: unique actor, operation and idempotency key.
        UniqueConstraint(
            "merchant_id",
            "actor_kind",
            "actor_id",
            "operation",
            "idempotency_key",
            name="uq_commands_actor_operation_key",
        ),
        CheckConstraint(
            "(status = 'in_progress') = (completed_at IS NULL)",
            name="completion_matches_status",
        ),
    )


class AuditEntry(Base):
    """The ordered, append-only history (TDD section 3 and 7).

    `id` is an identity column, so ordering is physical and cheap. The app role
    gets INSERT and SELECT only: a denial is recorded here and survives the
    rejected command.
    """

    __tablename__ = "audit"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    merchant_id: Mapped[uuid.UUID] = mapped_column(
        PgUUID(as_uuid=True), ForeignKey(f"{SCHEMA}.merchants.id"), nullable=False
    )
    at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())
    actor_kind: Mapped[str] = mapped_column(Text, nullable=False)
    actor_id: Mapped[uuid.UUID | None] = mapped_column(PgUUID(as_uuid=True), nullable=True)
    action: Mapped[str] = mapped_column(Text, nullable=False)
    reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    #: The request trace ID, so a log line and an audit row can be joined.
    correlation_id: Mapped[str | None] = mapped_column(Text, nullable=True)
    case_id: Mapped[uuid.UUID | None] = mapped_column(PgUUID(as_uuid=True), nullable=True)
    case_revision: Mapped[int | None] = mapped_column(Integer, nullable=True)
    details: Mapped[dict] = mapped_column(JSONB, nullable=False, server_default=text("'{}'::jsonb"))

    __table_args__ = (
        enum_check("actor_kind", ACTOR_KINDS),
        non_empty("action"),
        CheckConstraint("case_revision IS NULL OR case_revision >= 1", name="revision_positive"),
        Index("ix_audit_case_sequence", "merchant_id", "case_id", "id"),
        Index("ix_audit_merchant_time", "merchant_id", "at"),
    )


class Incident(Base):
    """A sanitized operational error: the fallback record when a workflow fails."""

    __tablename__ = "incidents"

    id: Mapped[uuid.UUID] = uuid_pk()
    merchant_id: Mapped[uuid.UUID | None] = mapped_column(
        PgUUID(as_uuid=True), ForeignKey(f"{SCHEMA}.merchants.id"), nullable=True
    )
    job_id: Mapped[uuid.UUID | None] = mapped_column(
        PgUUID(as_uuid=True), ForeignKey(f"{SCHEMA}.jobs.id"), nullable=True
    )
    kind: Mapped[str] = mapped_column(Text, nullable=False)
    severity: Mapped[str] = mapped_column(Text, nullable=False, server_default="error")
    message: Mapped[str] = mapped_column(Text, nullable=False)
    correlation_id: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = created_at()
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    __table_args__ = (
        enum_check("severity", INCIDENT_SEVERITIES),
        non_empty("kind"),
        non_empty("message"),
        Index("ix_incidents_open", "merchant_id", "created_at", postgresql_where=text("resolved_at IS NULL")),
    )


class RetentionRun(Base):
    """One retention pass and what it purged (D-017)."""

    __tablename__ = "retention_runs"

    id: Mapped[uuid.UUID] = uuid_pk()
    merchant_id: Mapped[uuid.UUID | None] = mapped_column(
        PgUUID(as_uuid=True), ForeignKey(f"{SCHEMA}.merchants.id"), nullable=True
    )
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    status: Mapped[str] = mapped_column(Text, nullable=False, server_default="running")
    purged: Mapped[dict] = mapped_column(JSONB, nullable=False, server_default=text("'{}'::jsonb"))
    note: Mapped[str | None] = mapped_column(Text, nullable=True)

    __table_args__ = (
        enum_check("status", RETENTION_STATUSES),
        CheckConstraint("status = 'running' OR finished_at IS NOT NULL", name="finished_when_terminal"),
    )
