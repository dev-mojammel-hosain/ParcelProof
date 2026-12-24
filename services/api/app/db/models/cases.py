"""Case, calculation, draft, decision, action and receipt tables (B04).

TDD section 3 and 7 shape this file: one case per parcel, exactly one immutable
calculation per case revision, one active draft per case, one terminal decision
per draft, and one receipt per action and per case revision for an inquiry.
"""

from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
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

from app.db.base import (
    SCHEMA,
    Base,
    created_at,
    delta_check,
    enum_check,
    external_ref,
    money_check,
    non_empty,
    updated_at,
    uuid_pk,
)

CASE_STATES = ("UPDATING", "WAITING", "BLOCKED", "MATCHED", "REVIEW")
CALCULATION_STATES = ("WAITING", "BLOCKED", "MATCHED", "REVIEW")
DRAFT_STATES = ("pending", "approved", "rejected", "expired", "superseded", "cancelled")
DECISIONS = ("approve", "reject")
ACTION_KINDS = ("inquiry",)
ACTION_STATES = ("scheduled", "sent", "cancelled", "expired", "failed")


class Case(Base):
    """One dispute case, one per parcel, with a monotonic revision."""

    __tablename__ = "cases"

    id: Mapped[uuid.UUID] = uuid_pk()
    merchant_id: Mapped[uuid.UUID] = mapped_column(
        PgUUID(as_uuid=True), ForeignKey(f"{SCHEMA}.merchants.id"), nullable=False
    )
    parcel_id: Mapped[uuid.UUID] = mapped_column(PgUUID(as_uuid=True), nullable=False)
    public_ref: Mapped[str] = mapped_column(Text, nullable=False, unique=True)
    state: Mapped[str] = mapped_column(Text, nullable=False, server_default="WAITING")
    revision: Mapped[int] = mapped_column(Integer, nullable=False, server_default="1")
    owner_user_id: Mapped[uuid.UUID | None] = mapped_column(
        PgUUID(as_uuid=True), ForeignKey(f"{SCHEMA}.users.id"), nullable=True
    )
    #: Ageing starts at the first unresolved divergence and resets only on
    #: MATCHED (M-07, TDD section 10).
    first_divergence_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    revision_time: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())
    created_at: Mapped[datetime] = created_at()
    updated_at: Mapped[datetime] = updated_at()

    __table_args__ = (
        ForeignKeyConstraint(
            ["merchant_id", "parcel_id"],
            [f"{SCHEMA}.parcels.merchant_id", f"{SCHEMA}.parcels.id"],
        ),
        enum_check("state", CASE_STATES),
        CheckConstraint("revision >= 1", name="revision_positive"),
        external_ref("public_ref"),
        # TDD section 3: each parcel has one stable case ID.
        UniqueConstraint("merchant_id", "parcel_id", name="uq_cases_merchant_parcel"),
        UniqueConstraint("merchant_id", "id", name="uq_cases_merchant_scope"),
        Index("ix_cases_queue", "merchant_id", "state", "created_at"),
        Index("ix_cases_ageing", "merchant_id", "state", "first_divergence_at"),
        Index("ix_cases_owner", "merchant_id", "owner_user_id", "state"),
    )


class Calculation(Base):
    """One immutable result per case revision (TDD section 4).

    Written once and never updated: the app role is granted INSERT and SELECT
    only on this table, so a correction produces a new revision instead.
    """

    __tablename__ = "calculations"

    id: Mapped[uuid.UUID] = uuid_pk()
    merchant_id: Mapped[uuid.UUID] = mapped_column(
        PgUUID(as_uuid=True), ForeignKey(f"{SCHEMA}.merchants.id"), nullable=False
    )
    case_id: Mapped[uuid.UUID] = mapped_column(PgUUID(as_uuid=True), nullable=False)
    case_revision: Mapped[int] = mapped_column(Integer, nullable=False)
    state: Mapped[str] = mapped_column(Text, nullable=False)

    order_total_minor: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    collected_minor: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    fee_minor: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    mode: Mapped[str | None] = mapped_column(Text, nullable=True)
    expected_minor: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    paid_minor: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    #: Signed: negative is an overpayment (TDD section 4).
    delta_minor: Mapped[int | None] = mapped_column(BigInteger, nullable=True)

    policy_version: Mapped[int | None] = mapped_column(Integer, nullable=True)
    rule_version: Mapped[str] = mapped_column(Text, nullable=False)
    reason_code: Mapped[str] = mapped_column(Text, nullable=False)
    event_refs: Mapped[dict] = mapped_column(JSONB, nullable=False, server_default=text("'{}'::jsonb"))
    created_at: Mapped[datetime] = created_at()

    __table_args__ = (
        ForeignKeyConstraint(
            ["merchant_id", "case_id"],
            [f"{SCHEMA}.cases.merchant_id", f"{SCHEMA}.cases.id"],
        ),
        enum_check("state", CALCULATION_STATES),
        enum_check("mode", ("NET", "INVOICED"), name="mode_enum"),
        CheckConstraint("case_revision >= 1", name="revision_positive"),
        money_check("order_total_minor"),
        money_check("collected_minor"),
        money_check("fee_minor"),
        money_check("expected_minor"),
        money_check("paid_minor"),
        delta_check("delta_minor"),
        non_empty("rule_version"),
        non_empty("reason_code"),
        # TDD section 4: MATCHED is published only for a zero difference.
        CheckConstraint("state <> 'MATCHED' OR delta_minor = 0", name="matched_means_zero_delta"),
        UniqueConstraint("case_id", "case_revision", name="uq_calculations_case_revision"),
    )


class Draft(Base):
    """A frozen inquiry body awaiting review (TDD section 7).

    One active draft per case is a partial unique index, so a second submission
    while one is pending is rejected by the database rather than by a race-prone
    read-then-write.
    """

    __tablename__ = "drafts"

    id: Mapped[uuid.UUID] = uuid_pk()
    merchant_id: Mapped[uuid.UUID] = mapped_column(
        PgUUID(as_uuid=True), ForeignKey(f"{SCHEMA}.merchants.id"), nullable=False
    )
    case_id: Mapped[uuid.UUID] = mapped_column(PgUUID(as_uuid=True), nullable=False)
    case_revision: Mapped[int] = mapped_column(Integer, nullable=False)
    author_user_id: Mapped[uuid.UUID] = mapped_column(
        PgUUID(as_uuid=True), ForeignKey(f"{SCHEMA}.users.id"), nullable=False
    )
    body: Mapped[str] = mapped_column(Text, nullable=False)
    cited_event_ids: Mapped[dict] = mapped_column(JSONB, nullable=False, server_default=text("'[]'::jsonb"))
    state: Mapped[str] = mapped_column(Text, nullable=False, server_default="pending")
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    prior_draft_id: Mapped[uuid.UUID | None] = mapped_column(
        PgUUID(as_uuid=True), ForeignKey(f"{SCHEMA}.drafts.id"), nullable=True
    )
    created_at: Mapped[datetime] = created_at()

    __table_args__ = (
        ForeignKeyConstraint(
            ["merchant_id", "case_id"],
            [f"{SCHEMA}.cases.merchant_id", f"{SCHEMA}.cases.id"],
        ),
        enum_check("state", DRAFT_STATES),
        CheckConstraint("case_revision >= 1", name="revision_positive"),
        non_empty("body"),
        Index(
            "uq_drafts_one_pending_per_case",
            "merchant_id",
            "case_id",
            unique=True,
            postgresql_where=text("state = 'pending'"),
        ),
        Index("ix_drafts_case_revision", "merchant_id", "case_id", "case_revision"),
    )


class Decision(Base):
    """One terminal review decision per draft (TDD section 7)."""

    __tablename__ = "decisions"

    id: Mapped[uuid.UUID] = uuid_pk()
    merchant_id: Mapped[uuid.UUID] = mapped_column(
        PgUUID(as_uuid=True), ForeignKey(f"{SCHEMA}.merchants.id"), nullable=False
    )
    draft_id: Mapped[uuid.UUID] = mapped_column(PgUUID(as_uuid=True), ForeignKey(f"{SCHEMA}.drafts.id"), nullable=False)
    case_id: Mapped[uuid.UUID] = mapped_column(PgUUID(as_uuid=True), nullable=False)
    case_revision: Mapped[int] = mapped_column(Integer, nullable=False)
    reviewer_user_id: Mapped[uuid.UUID] = mapped_column(
        PgUUID(as_uuid=True), ForeignKey(f"{SCHEMA}.users.id"), nullable=False
    )
    decision: Mapped[str] = mapped_column(Text, nullable=False)
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    decided_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())

    __table_args__ = (
        ForeignKeyConstraint(
            ["merchant_id", "case_id"],
            [f"{SCHEMA}.cases.merchant_id", f"{SCHEMA}.cases.id"],
        ),
        enum_check("decision", DECISIONS),
        CheckConstraint("case_revision >= 1", name="revision_positive"),
        non_empty("reason"),
        UniqueConstraint("draft_id", name="uq_decisions_draft"),
    )


class Action(Base):
    """A scheduled or finished outbound action for one case revision."""

    __tablename__ = "actions"

    id: Mapped[uuid.UUID] = uuid_pk()
    merchant_id: Mapped[uuid.UUID] = mapped_column(
        PgUUID(as_uuid=True), ForeignKey(f"{SCHEMA}.merchants.id"), nullable=False
    )
    case_id: Mapped[uuid.UUID] = mapped_column(PgUUID(as_uuid=True), nullable=False)
    draft_id: Mapped[uuid.UUID] = mapped_column(PgUUID(as_uuid=True), ForeignKey(f"{SCHEMA}.drafts.id"), nullable=False)
    case_revision: Mapped[int] = mapped_column(Integer, nullable=False)
    kind: Mapped[str] = mapped_column(Text, nullable=False)
    state: Mapped[str] = mapped_column(Text, nullable=False, server_default="scheduled")
    scheduled_for: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = created_at()

    __table_args__ = (
        ForeignKeyConstraint(
            ["merchant_id", "case_id"],
            [f"{SCHEMA}.cases.merchant_id", f"{SCHEMA}.cases.id"],
        ),
        enum_check("kind", ACTION_KINDS),
        enum_check("state", ACTION_STATES),
        CheckConstraint("case_revision >= 1", name="revision_positive"),
        # One live inquiry per case revision; a cancelled one frees the slot.
        Index(
            "uq_actions_live_per_revision",
            "merchant_id",
            "case_id",
            "case_revision",
            "kind",
            unique=True,
            postgresql_where=text("state IN ('scheduled', 'sent')"),
        ),
    )


class Receipt(Base):
    """The simulator's proof of delivery for one action. Immutable.

    Both uniqueness rules from TDD section 3 live here: one receipt per action,
    and one per case revision for the inquiry kind.
    """

    __tablename__ = "receipts"

    id: Mapped[uuid.UUID] = uuid_pk()
    merchant_id: Mapped[uuid.UUID] = mapped_column(
        PgUUID(as_uuid=True), ForeignKey(f"{SCHEMA}.merchants.id"), nullable=False
    )
    action_id: Mapped[uuid.UUID] = mapped_column(
        PgUUID(as_uuid=True), ForeignKey(f"{SCHEMA}.actions.id"), nullable=False
    )
    case_id: Mapped[uuid.UUID] = mapped_column(PgUUID(as_uuid=True), nullable=False)
    case_revision: Mapped[int] = mapped_column(Integer, nullable=False)
    kind: Mapped[str] = mapped_column(Text, nullable=False)
    destination: Mapped[str] = mapped_column(Text, nullable=False)
    body_digest: Mapped[str] = mapped_column(Text, nullable=False)
    issued_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())

    __table_args__ = (
        ForeignKeyConstraint(
            ["merchant_id", "case_id"],
            [f"{SCHEMA}.cases.merchant_id", f"{SCHEMA}.cases.id"],
        ),
        enum_check("kind", ACTION_KINDS),
        CheckConstraint("case_revision >= 1", name="revision_positive"),
        UniqueConstraint("action_id", name="uq_receipts_action"),
        UniqueConstraint(
            "merchant_id",
            "case_id",
            "case_revision",
            "kind",
            name="uq_receipts_case_revision_kind",
        ),
    )
