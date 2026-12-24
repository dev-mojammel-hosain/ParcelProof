"""Messages, predictions and the model registry (B04).

Raw message text lives only here, never inside an immutable event or a result
snapshot, so retention can erase it independently (TDD §3, D-017). Scores are
stored as integer basis points: no float ever enters the database.
"""

from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import (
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

from app.db.base import SCHEMA, Base, created_at, enum_check, non_empty, uuid_pk

PREDICTION_SOURCES = ("model", "manual")
MODEL_STATUSES = ("candidate", "active", "retired", "rejected")


class Message(Base):
    """An inbound buyer message and its verified association."""

    __tablename__ = "messages"

    id: Mapped[uuid.UUID] = uuid_pk()
    merchant_id: Mapped[uuid.UUID] = mapped_column(
        PgUUID(as_uuid=True), ForeignKey(f"{SCHEMA}.merchants.id"), nullable=False
    )
    source_id: Mapped[uuid.UUID] = mapped_column(PgUUID(as_uuid=True), nullable=False)
    external_id: Mapped[str] = mapped_column(Text, nullable=False)
    #: Set only from a trusted order association; otherwise the message is
    #: "unlinked" and appears in the D-024 queue.
    buyer_ref: Mapped[str | None] = mapped_column(Text, nullable=True)
    parcel_id: Mapped[uuid.UUID | None] = mapped_column(PgUUID(as_uuid=True), nullable=True)
    case_id: Mapped[uuid.UUID | None] = mapped_column(PgUUID(as_uuid=True), nullable=True)
    raw_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    normalized_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    received_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())
    purged_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    __table_args__ = (
        ForeignKeyConstraint(
            ["merchant_id", "source_id"],
            [f"{SCHEMA}.sources.merchant_id", f"{SCHEMA}.sources.id"],
        ),
        UniqueConstraint("merchant_id", "source_id", "external_id", name="uq_messages_external_id"),
        CheckConstraint("external_id ~ '^[A-Za-z0-9_-]{1,64}$'", name="external_id_format"),
        # Retention erases text but keeps the row and its association.
        CheckConstraint(
            "purged_at IS NULL OR (raw_text IS NULL AND normalized_text IS NULL)",
            name="purge_clears_text",
        ),
        Index("ix_messages_case", "merchant_id", "case_id"),
        Index("ix_messages_unlinked", "merchant_id", "case_id", postgresql_where=text("case_id IS NULL")),
    )


class Prediction(Base):
    """A model or manual label for one message."""

    __tablename__ = "predictions"

    id: Mapped[uuid.UUID] = uuid_pk()
    merchant_id: Mapped[uuid.UUID] = mapped_column(
        PgUUID(as_uuid=True), ForeignKey(f"{SCHEMA}.merchants.id"), nullable=False
    )
    message_id: Mapped[uuid.UUID] = mapped_column(
        PgUUID(as_uuid=True), ForeignKey(f"{SCHEMA}.messages.id"), nullable=False
    )
    model_version: Mapped[str] = mapped_column(Text, nullable=False)
    label: Mapped[str] = mapped_column(Text, nullable=False)
    #: 0-10000 basis points; deliberately not a float (D-013).
    score_bps: Mapped[int | None] = mapped_column(Integer, nullable=True)
    source: Mapped[str] = mapped_column(Text, nullable=False, server_default="model")
    corrected_label: Mapped[str | None] = mapped_column(Text, nullable=True)
    reviewed_by: Mapped[uuid.UUID | None] = mapped_column(
        PgUUID(as_uuid=True), ForeignKey(f"{SCHEMA}.users.id"), nullable=True
    )
    created_at: Mapped[datetime] = created_at()

    __table_args__ = (
        enum_check("source", PREDICTION_SOURCES),
        non_empty("label"),
        non_empty("model_version"),
        CheckConstraint("score_bps IS NULL OR (score_bps >= 0 AND score_bps <= 10000)", name="score_bps_range"),
        CheckConstraint(
            "source <> 'manual' OR reviewed_by IS NOT NULL",
            name="manual_label_has_reviewer",
        ),
        UniqueConstraint("message_id", "model_version", name="uq_predictions_message_model"),
    )


class ModelRegistry(Base):
    """Versioned local inference artefacts and their status."""

    __tablename__ = "model_registry"

    id: Mapped[uuid.UUID] = uuid_pk()
    model_id: Mapped[str] = mapped_column(Text, nullable=False, unique=True)
    artifact_path: Mapped[str | None] = mapped_column(Text, nullable=True)
    metrics: Mapped[dict] = mapped_column(JSONB, nullable=False, server_default=text("'{}'::jsonb"))
    status: Mapped[str] = mapped_column(Text, nullable=False, server_default="candidate")
    created_at: Mapped[datetime] = created_at()
    activated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    __table_args__ = (
        enum_check("status", MODEL_STATUSES),
        non_empty("model_id"),
        # At most one active model at a time.
        Index(
            "uq_model_registry_single_active",
            "status",
            unique=True,
            postgresql_where=text("status = 'active'"),
        ),
        CheckConstraint(
            "status <> 'active' OR activated_at IS NOT NULL",
            name="active_model_has_activation_time",
        ),
    )
