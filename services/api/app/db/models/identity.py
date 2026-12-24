"""Identity tables: merchants, users, memberships, sessions (B04)."""

from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import Boolean, CheckConstraint, DateTime, ForeignKey, Index, Text, UniqueConstraint, func
from sqlalchemy.dialects.postgresql import UUID as PgUUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import SCHEMA, Base, created_at, enum_check, external_ref, non_empty, uuid_pk

DESK_ROLES = ("analyst", "reviewer", "lead", "maintainer")


class Merchant(Base):
    """One merchant. The sandbox has exactly one (B05 seeds it)."""

    __tablename__ = "merchants"

    id: Mapped[uuid.UUID] = uuid_pk()
    merchant_ref: Mapped[str] = mapped_column(Text, nullable=False, unique=True)
    display_name: Mapped[str] = mapped_column(Text, nullable=False)
    currency: Mapped[str] = mapped_column(Text, nullable=False, server_default="BDT")
    environment: Mapped[str] = mapped_column(Text, nullable=False, server_default="sandbox")
    created_at: Mapped[datetime] = created_at()

    __table_args__ = (
        non_empty("display_name"),
        external_ref("merchant_ref"),
        enum_check("currency", ("BDT",)),
        enum_check("environment", ("sandbox", "test")),
    )


class User(Base):
    """A desk user. Global: one person may hold a role per merchant."""

    __tablename__ = "users"

    id: Mapped[uuid.UUID] = uuid_pk()
    username: Mapped[str] = mapped_column(Text, nullable=False, unique=True)
    display_name: Mapped[str] = mapped_column(Text, nullable=False)
    #: Set by B05; the column exists now so the schema is created once.
    password_hash: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default="true")
    created_at: Mapped[datetime] = created_at()

    __table_args__ = (
        external_ref("username"),
        non_empty("display_name"),
    )


class Membership(Base):
    """A desk role for one user in one merchant."""

    __tablename__ = "memberships"

    id: Mapped[uuid.UUID] = uuid_pk()
    merchant_id: Mapped[uuid.UUID] = mapped_column(
        PgUUID(as_uuid=True), ForeignKey(f"{SCHEMA}.merchants.id"), nullable=False
    )
    user_id: Mapped[uuid.UUID] = mapped_column(PgUUID(as_uuid=True), ForeignKey(f"{SCHEMA}.users.id"), nullable=False)
    role: Mapped[str] = mapped_column(Text, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default="true")
    created_at: Mapped[datetime] = created_at()

    __table_args__ = (
        enum_check("role", DESK_ROLES),
        UniqueConstraint("merchant_id", "user_id", "role", name="uq_memberships_merchant_user_role"),
        # One active desk role per member in the demo (TDD §3).
        UniqueConstraint("merchant_id", "user_id", "is_active", name="uq_memberships_one_active_role"),
    )


class Session(Base):
    """An opaque server session. The token itself is never stored (B05)."""

    __tablename__ = "sessions"

    id: Mapped[uuid.UUID] = uuid_pk()
    user_id: Mapped[uuid.UUID] = mapped_column(PgUUID(as_uuid=True), ForeignKey(f"{SCHEMA}.users.id"), nullable=False)
    token_hash: Mapped[str] = mapped_column(Text, nullable=False, unique=True)
    issued_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())
    last_seen_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())
    idle_expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    absolute_expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    __table_args__ = (
        # 30-minute idle and 8-hour absolute expiry (TDD §9), bounded here.
        CheckConstraint("idle_expires_at <= absolute_expires_at", name="idle_within_absolute"),
        CheckConstraint("absolute_expires_at > issued_at", name="expiry_after_issue"),
        Index("ix_sessions_user_id_revoked_at", "user_id", "revoked_at"),
    )
