"""Sources, credentials, parcels and staged imports (B04).

The parcel row is the unit of concurrency: TDD §7 locks it with
`SELECT FOR UPDATE` before touching any child. Its identity is
`(merchant_id, courier_id, parcel_ref)`, so the same reference under a different
credential-bound courier is a different parcel and never mutates this one
(D-015).
"""

from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Integer,
    Text,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import UUID as PgUUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import SCHEMA, Base, created_at, enum_check, external_ref, non_empty, uuid_pk

SOURCE_KINDS = ("order", "payout", "delivery", "message")
IMPORT_STATUSES = ("staged", "processing", "completed", "failed", "rejected")
ROW_OUTCOMES = ("pending", "accepted", "duplicate", "historical", "conflicting", "invalid")


class Courier(Base):
    """A courier. Global; parcels are scoped per (merchant, courier, ref)."""

    __tablename__ = "couriers"

    id: Mapped[uuid.UUID] = uuid_pk()
    courier_ref: Mapped[str] = mapped_column(Text, nullable=False, unique=True)
    display_name: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = created_at()

    __table_args__ = (
        external_ref("courier_ref"),
        non_empty("display_name"),
    )


class Source(Base):
    """A data source of one kind for one merchant."""

    __tablename__ = "sources"

    id: Mapped[uuid.UUID] = uuid_pk()
    merchant_id: Mapped[uuid.UUID] = mapped_column(
        PgUUID(as_uuid=True), ForeignKey(f"{SCHEMA}.merchants.id"), nullable=False
    )
    kind: Mapped[str] = mapped_column(Text, nullable=False)
    name: Mapped[str] = mapped_column(Text, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default="true")
    created_at: Mapped[datetime] = created_at()

    __table_args__ = (
        enum_check("kind", SOURCE_KINDS),
        non_empty("name"),
        UniqueConstraint("merchant_id", "kind", "name", name="uq_sources_merchant_kind_name"),
        # Every child references (merchant_id, id) so it cannot cross merchants.
        UniqueConstraint("merchant_id", "id", name="uq_sources_merchant_scope"),
    )


class SourceCredential(Base):
    """Binds a source to exactly one courier (D-015).

    Courier attribution is server-side: no CSV or request body carries a courier,
    so this row decides it.
    """

    __tablename__ = "source_credentials"

    id: Mapped[uuid.UUID] = uuid_pk()
    merchant_id: Mapped[uuid.UUID] = mapped_column(
        PgUUID(as_uuid=True), ForeignKey(f"{SCHEMA}.merchants.id"), nullable=False
    )
    source_id: Mapped[uuid.UUID] = mapped_column(PgUUID(as_uuid=True), nullable=False)
    courier_id: Mapped[uuid.UUID] = mapped_column(
        PgUUID(as_uuid=True), ForeignKey(f"{SCHEMA}.couriers.id"), nullable=False
    )
    label: Mapped[str] = mapped_column(Text, nullable=False)
    secret_hash: Mapped[str] = mapped_column(Text, nullable=False)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = created_at()

    __table_args__ = (
        ForeignKeyConstraint(
            ["merchant_id", "source_id"],
            [f"{SCHEMA}.sources.merchant_id", f"{SCHEMA}.sources.id"],
        ),
        non_empty("label"),
        UniqueConstraint("merchant_id", "label", name="uq_source_credentials_merchant_label"),
    )


class Parcel(Base):
    """One physical parcel, scoped to a merchant and a courier."""

    __tablename__ = "parcels"

    id: Mapped[uuid.UUID] = uuid_pk()
    merchant_id: Mapped[uuid.UUID] = mapped_column(
        PgUUID(as_uuid=True), ForeignKey(f"{SCHEMA}.merchants.id"), nullable=False
    )
    courier_id: Mapped[uuid.UUID] = mapped_column(
        PgUUID(as_uuid=True), ForeignKey(f"{SCHEMA}.couriers.id"), nullable=False
    )
    parcel_ref: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = created_at()

    __table_args__ = (
        external_ref("parcel_ref"),
        # TDD §3: unique parcel identity.
        UniqueConstraint("merchant_id", "courier_id", "parcel_ref", name="uq_parcels_identity"),
        UniqueConstraint("merchant_id", "id", name="uq_parcels_merchant_scope"),
    )


class Import(Base):
    """One uploaded file and its outcome."""

    __tablename__ = "imports"

    id: Mapped[uuid.UUID] = uuid_pk()
    merchant_id: Mapped[uuid.UUID] = mapped_column(
        PgUUID(as_uuid=True), ForeignKey(f"{SCHEMA}.merchants.id"), nullable=False
    )
    source_id: Mapped[uuid.UUID] = mapped_column(PgUUID(as_uuid=True), nullable=False)
    file_name: Mapped[str] = mapped_column(Text, nullable=False)
    file_digest: Mapped[str] = mapped_column(Text, nullable=False)
    parser_version: Mapped[str] = mapped_column(Text, nullable=False)
    row_count: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    status: Mapped[str] = mapped_column(Text, nullable=False, server_default="staged")
    created_at: Mapped[datetime] = created_at()
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    __table_args__ = (
        ForeignKeyConstraint(
            ["merchant_id", "source_id"],
            [f"{SCHEMA}.sources.merchant_id", f"{SCHEMA}.sources.id"],
        ),
        enum_check("status", IMPORT_STATUSES),
        non_empty("file_name"),
        CheckConstraint("row_count >= 0", name="row_count_non_negative"),
        UniqueConstraint("merchant_id", "id", name="uq_imports_merchant_scope"),
        # A terminal file has a completion time; an open one has none.
        CheckConstraint(
            "(status IN ('completed', 'failed', 'rejected')) = (completed_at IS NOT NULL)",
            name="completed_at_terminal",
        ),
    )


class ImportRow(Base):
    """One staged line. Terminal outcome, error code and event link (TDD §3).

    `parcel_ref` is populated at staging so a correction can pause decisions for
    the parcels it touches before the row reaches a terminal outcome (M-15).
    """

    __tablename__ = "import_rows"

    id: Mapped[uuid.UUID] = uuid_pk()
    merchant_id: Mapped[uuid.UUID] = mapped_column(
        PgUUID(as_uuid=True), ForeignKey(f"{SCHEMA}.merchants.id"), nullable=False
    )
    import_id: Mapped[uuid.UUID] = mapped_column(PgUUID(as_uuid=True), nullable=False)
    row_number: Mapped[int] = mapped_column(Integer, nullable=False)
    parcel_ref: Mapped[str | None] = mapped_column(Text, nullable=True)
    outcome: Mapped[str] = mapped_column(Text, nullable=False, server_default="pending")
    error_code: Mapped[str | None] = mapped_column(Text, nullable=True)
    source_event_id: Mapped[uuid.UUID | None] = mapped_column(PgUUID(as_uuid=True), nullable=True)
    row_digest: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = created_at()

    __table_args__ = (
        ForeignKeyConstraint(
            ["merchant_id", "import_id"],
            [f"{SCHEMA}.imports.merchant_id", f"{SCHEMA}.imports.id"],
        ),
        enum_check("outcome", ROW_OUTCOMES),
        CheckConstraint("row_number >= 1", name="row_number_positive"),
        UniqueConstraint("import_id", "row_number", name="uq_import_rows_import_number"),
        # A terminal outcome must name the event, or carry a reason why not.
        CheckConstraint(
            "outcome <> 'accepted' OR source_event_id IS NOT NULL",
            name="accepted_row_links_event",
        ),
        CheckConstraint(
            "outcome NOT IN ('invalid', 'conflicting') OR error_code IS NOT NULL",
            name="problem_row_has_code",
        ),
    )
