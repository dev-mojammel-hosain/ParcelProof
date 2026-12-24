"""Evidence: source events, heads, conflicts and courier agreements (B04).

This is the heart of TDD sections 3 and 4. A source event is immutable; the
*head* is the only mutable pointer and moves to a newer trusted version.
Conflict and agreement rules are expressed as constraints wherever the database
can hold them, so later batches rely on them instead of re-checking.
"""

from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import (
    BigInteger,
    Boolean,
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
from sqlalchemy.dialects.postgresql import JSONB, ExcludeConstraint
from sqlalchemy.dialects.postgresql import UUID as PgUUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import MAX_MINOR_UNITS, SCHEMA, Base, created_at, enum_check, money_check, uuid_pk

SLOT_KINDS = ("order", "delivery", "payout")
DELIVERY_KINDS = ("full", "partial", "return")
EVENT_ORIGINS = ("import", "delivery_api", "manual")
AGREEMENT_MODES = ("NET", "INVOICED")
CONFLICT_STATES = ("open", "resolved")


class SourceEvent(Base):
    """One fact from a source. Immutable once written.

    `slot_kind` plus `slot_line_ref` is the source slot of D-014: versions are
    compared only inside one slot, so a delivery never supersedes a payout. The
    typed money columns exist so the range rules are enforceable here rather than
    only in application code.
    """

    __tablename__ = "source_events"

    id: Mapped[uuid.UUID] = uuid_pk()
    merchant_id: Mapped[uuid.UUID] = mapped_column(
        PgUUID(as_uuid=True), ForeignKey(f"{SCHEMA}.merchants.id"), nullable=False
    )
    source_id: Mapped[uuid.UUID] = mapped_column(PgUUID(as_uuid=True), nullable=False)
    courier_id: Mapped[uuid.UUID] = mapped_column(PgUUID(as_uuid=True), nullable=False)
    parcel_id: Mapped[uuid.UUID] = mapped_column(PgUUID(as_uuid=True), nullable=False)

    external_id: Mapped[str] = mapped_column(Text, nullable=False)
    slot_kind: Mapped[str] = mapped_column(Text, nullable=False)
    slot_line_ref: Mapped[str | None] = mapped_column(Text, nullable=True)
    source_version: Mapped[int] = mapped_column(Integer, nullable=False)

    #: Digest of the comparable facts only; transport ids, file names and receipt
    #: timestamps are excluded (TDD section 4).
    facts_digest: Mapped[str] = mapped_column(Text, nullable=False)
    #: Digest of the received payload, for duplicate transport detection.
    payload_digest: Mapped[str] = mapped_column(Text, nullable=False)
    facts: Mapped[dict] = mapped_column(JSONB, nullable=False)

    origin: Mapped[str] = mapped_column(Text, nullable=False)
    observed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    received_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())
    import_row_id: Mapped[uuid.UUID | None] = mapped_column(PgUUID(as_uuid=True), nullable=True)

    total_minor: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    collected_minor: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    paid_minor: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    partial_approved: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    delivery_kind: Mapped[str | None] = mapped_column(Text, nullable=True)

    __table_args__ = (
        ForeignKeyConstraint(
            ["merchant_id", "source_id"],
            [f"{SCHEMA}.sources.merchant_id", f"{SCHEMA}.sources.id"],
        ),
        ForeignKeyConstraint(
            ["merchant_id", "parcel_id"],
            [f"{SCHEMA}.parcels.merchant_id", f"{SCHEMA}.parcels.id"],
        ),
        enum_check("slot_kind", SLOT_KINDS),
        enum_check("origin", EVENT_ORIGINS),
        enum_check("delivery_kind", DELIVERY_KINDS, name="delivery_kind_enum"),
        CheckConstraint("source_version >= 1", name="source_version_positive"),
        # Only a payout slot carries a line reference (D-014).
        CheckConstraint(
            "(slot_kind = 'payout') = (slot_line_ref IS NOT NULL)",
            name="slot_line_ref_only_payout",
        ),
        money_check("total_minor"),
        money_check("collected_minor"),
        money_check("paid_minor"),
        # Each kind carries exactly its own facts.
        CheckConstraint(
            "slot_kind <> 'order' OR (total_minor IS NOT NULL AND collected_minor IS NULL "
            "AND paid_minor IS NULL AND delivery_kind IS NULL)",
            name="order_shape",
        ),
        CheckConstraint(
            "slot_kind <> 'delivery' OR (collected_minor IS NOT NULL AND delivery_kind IS NOT NULL "
            "AND total_minor IS NULL AND paid_minor IS NULL)",
            name="delivery_shape",
        ),
        CheckConstraint(
            "slot_kind <> 'payout' OR (paid_minor IS NOT NULL AND total_minor IS NULL "
            "AND collected_minor IS NULL AND delivery_kind IS NULL)",
            name="payout_shape",
        ),
        # Partial approval belongs to a partial delivery and nowhere else.
        CheckConstraint(
            "(delivery_kind = 'partial') = (partial_approved IS NOT NULL)",
            name="partial_approval_only_partial",
        ),
        # TDD section 3: unique merchant, source and external ID.
        UniqueConstraint("merchant_id", "source_id", "external_id", name="uq_source_events_external_id"),
        Index(
            "ix_source_events_slot_version",
            "merchant_id",
            "parcel_id",
            "slot_kind",
            "slot_line_ref",
            "source_version",
        ),
        Index("ix_source_events_facts_digest", "merchant_id", "source_id", "facts_digest"),
    )


class EvidenceHead(Base):
    """The current accepted event for one source slot of one parcel.

    Two partial unique indexes rather than one, because `slot_line_ref` is NULL
    for order and delivery slots and PostgreSQL treats NULLs as distinct.
    """

    __tablename__ = "evidence_heads"

    id: Mapped[uuid.UUID] = uuid_pk()
    merchant_id: Mapped[uuid.UUID] = mapped_column(
        PgUUID(as_uuid=True), ForeignKey(f"{SCHEMA}.merchants.id"), nullable=False
    )
    parcel_id: Mapped[uuid.UUID] = mapped_column(PgUUID(as_uuid=True), nullable=False)
    slot_kind: Mapped[str] = mapped_column(Text, nullable=False)
    slot_line_ref: Mapped[str | None] = mapped_column(Text, nullable=True)
    accepted_event_id: Mapped[uuid.UUID] = mapped_column(
        PgUUID(as_uuid=True), ForeignKey(f"{SCHEMA}.source_events.id"), nullable=False
    )
    accepted_version: Mapped[int] = mapped_column(Integer, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now()
    )

    __table_args__ = (
        ForeignKeyConstraint(
            ["merchant_id", "parcel_id"],
            [f"{SCHEMA}.parcels.merchant_id", f"{SCHEMA}.parcels.id"],
        ),
        enum_check("slot_kind", SLOT_KINDS),
        CheckConstraint("accepted_version >= 1", name="accepted_version_positive"),
        CheckConstraint(
            "(slot_kind = 'payout') = (slot_line_ref IS NOT NULL)",
            name="slot_line_ref_only_payout",
        ),
        Index(
            "uq_evidence_heads_slot_no_line",
            "merchant_id",
            "parcel_id",
            "slot_kind",
            unique=True,
            postgresql_where=text("slot_line_ref IS NULL"),
        ),
        Index(
            "uq_evidence_heads_slot_with_line",
            "merchant_id",
            "parcel_id",
            "slot_kind",
            "slot_line_ref",
            unique=True,
            postgresql_where=text("slot_line_ref IS NOT NULL"),
        ),
    )


class Conflict(Base):
    """An open or resolved evidence conflict on one slot (TDD section 4)."""

    __tablename__ = "conflicts"

    id: Mapped[uuid.UUID] = uuid_pk()
    merchant_id: Mapped[uuid.UUID] = mapped_column(
        PgUUID(as_uuid=True), ForeignKey(f"{SCHEMA}.merchants.id"), nullable=False
    )
    parcel_id: Mapped[uuid.UUID] = mapped_column(PgUUID(as_uuid=True), nullable=False)
    slot_kind: Mapped[str] = mapped_column(Text, nullable=False)
    slot_line_ref: Mapped[str | None] = mapped_column(Text, nullable=True)
    disputed_event_id: Mapped[uuid.UUID] = mapped_column(
        PgUUID(as_uuid=True), ForeignKey(f"{SCHEMA}.source_events.id"), nullable=False
    )
    conflicting_event_id: Mapped[uuid.UUID | None] = mapped_column(
        PgUUID(as_uuid=True), ForeignKey(f"{SCHEMA}.source_events.id"), nullable=True
    )
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    state: Mapped[str] = mapped_column(Text, nullable=False, server_default="open")
    opened_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())
    resolution_note: Mapped[str | None] = mapped_column(Text, nullable=True)
    resolved_by: Mapped[uuid.UUID | None] = mapped_column(
        PgUUID(as_uuid=True), ForeignKey(f"{SCHEMA}.users.id"), nullable=True
    )
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    superseding_event_id: Mapped[uuid.UUID | None] = mapped_column(
        PgUUID(as_uuid=True), ForeignKey(f"{SCHEMA}.source_events.id"), nullable=True
    )

    __table_args__ = (
        ForeignKeyConstraint(
            ["merchant_id", "parcel_id"],
            [f"{SCHEMA}.parcels.merchant_id", f"{SCHEMA}.parcels.id"],
        ),
        enum_check("slot_kind", SLOT_KINDS),
        enum_check("state", CONFLICT_STATES),
        CheckConstraint(
            "(slot_kind = 'payout') = (slot_line_ref IS NOT NULL)",
            name="slot_line_ref_only_payout",
        ),
        # A resolved conflict records who, when, why and what superseded it.
        CheckConstraint(
            "state <> 'resolved' OR (resolved_at IS NOT NULL AND resolved_by IS NOT NULL "
            "AND resolution_note IS NOT NULL AND superseding_event_id IS NOT NULL)",
            name="resolution_complete",
        ),
        Index(
            "uq_conflicts_open_slot_no_line",
            "merchant_id",
            "parcel_id",
            "slot_kind",
            unique=True,
            postgresql_where=text("state = 'open' AND slot_line_ref IS NULL"),
        ),
        Index(
            "uq_conflicts_open_slot_with_line",
            "merchant_id",
            "parcel_id",
            "slot_kind",
            "slot_line_ref",
            unique=True,
            postgresql_where=text("state = 'open' AND slot_line_ref IS NOT NULL"),
        ),
    )


class Agreement(Base):
    """A courier fee agreement, valid over a half-open interval.

    Overlap is prevented by an exclusion constraint rather than by application
    code: TDD section 4 says to "never choose between overlaps silently", and a
    NET plus an INVOICED agreement covering the same instant is exactly that
    error. The migration creates the `btree_gist` extension this needs.
    """

    __tablename__ = "agreements"

    id: Mapped[uuid.UUID] = uuid_pk()
    merchant_id: Mapped[uuid.UUID] = mapped_column(
        PgUUID(as_uuid=True), ForeignKey(f"{SCHEMA}.merchants.id"), nullable=False
    )
    courier_id: Mapped[uuid.UUID] = mapped_column(
        PgUUID(as_uuid=True), ForeignKey(f"{SCHEMA}.couriers.id"), nullable=False
    )
    version: Mapped[int] = mapped_column(Integer, nullable=False)
    mode: Mapped[str] = mapped_column(Text, nullable=False)
    fee_minor: Mapped[int] = mapped_column(BigInteger, nullable=False)
    effective_start: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    effective_end: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    policy_ref: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = created_at()

    __table_args__ = (
        enum_check("mode", AGREEMENT_MODES),
        CheckConstraint("version >= 1", name="version_positive"),
        CheckConstraint(f"fee_minor >= 0 AND fee_minor <= {MAX_MINOR_UNITS}", name="fee_minor_range"),
        CheckConstraint("effective_start < effective_end", name="interval_positive"),
        UniqueConstraint("merchant_id", "courier_id", "version", name="uq_agreements_merchant_courier_version"),
        Index(
            "ix_agreements_effective_interval",
            "merchant_id",
            "courier_id",
            "effective_start",
            "effective_end",
        ),
        ExcludeConstraint(
            ("merchant_id", "="),
            ("courier_id", "="),
            (text("tstzrange(effective_start, effective_end)"), "&&"),
            using="gist",
            name="ex_agreements_no_overlap",
        ),
    )
