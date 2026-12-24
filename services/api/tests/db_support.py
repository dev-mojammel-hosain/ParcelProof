"""Database helpers for the B04 tests.

Every test runs inside a transaction that is rolled back, so the sandbox
database is never modified and no fixture cleanup is needed. The owner identity
is used for invariant tests: it may write everything, and the rollback makes the
temporary rows invisible.
"""

from __future__ import annotations

import os
import uuid
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass

from sqlalchemy import Engine, create_engine, text
from sqlalchemy.engine import URL, Connection

#: Environment key holding each role's password.
ROLE_KEYS = {
    "owner": ("PARCELPROOF_OWNER_USER", "parcelproof_owner", "PARCELPROOF_OWNER_PASSWORD"),
    "migrator": ("PARCELPROOF_MIGRATOR_USER", "parcelproof_migrator", "PARCELPROOF_MIGRATOR_PASSWORD"),
    "app": ("PARCELPROOF_APP_USER", "parcelproof_app", "PARCELPROOF_APP_PASSWORD"),
    "maint": ("PARCELPROOF_MAINT_USER", "parcelproof_maint", "PARCELPROOF_MAINT_PASSWORD"),
    # The automation identity owns a different database and must reach nothing here.
    "n8n": ("N8N_DB_USER", "n8n_owner", "N8N_DB_PASSWORD"),
}


def role_url(role: str, database: str | None = None) -> URL:
    """Build a URL for one of the four ParcelProof identities."""
    user_key, user_default, password_key = ROLE_KEYS[role]
    password = os.environ.get(password_key, "")
    return URL.create(
        drivername="postgresql+psycopg",
        username=os.environ.get(user_key, user_default),
        password=password,
        host=os.environ.get("POSTGRES_HOST", "db"),
        port=int(os.environ.get("POSTGRES_PORT", "5432")),
        database=database or os.environ.get("PARCELPROOF_DB_NAME", "parcelproof"),
    )


def engine_for(role: str, database: str | None = None) -> Engine:
    return create_engine(role_url(role, database), poolclass=None, connect_args={"connect_timeout": 5})


@contextmanager
def rolled_back(role: str = "owner") -> Iterator[Connection]:
    """A connection whose transaction is always rolled back."""
    engine = engine_for(role)
    connection = engine.connect()
    transaction = connection.begin()
    try:
        yield connection
    finally:
        transaction.rollback()
        connection.close()
        engine.dispose()


@dataclass(frozen=True)
class Seed:
    """The minimum realistic graph: merchant, courier, source and parcel."""

    merchant_id: uuid.UUID
    other_merchant_id: uuid.UUID
    courier_id: uuid.UUID
    source_id: uuid.UUID
    parcel_id: uuid.UUID
    other_parcel_id: uuid.UUID
    user_id: uuid.UUID


def seed_minimal(connection: Connection) -> Seed:
    """Insert two merchants' worth of scaffolding and return the identifiers."""

    def one(sql: str, **params: object):
        return connection.execute(text(sql), params).scalar_one()

    merchant = one(
        "INSERT INTO app.merchants (merchant_ref, display_name) VALUES (:r, :n) RETURNING id",
        r="M-B04",
        n="B04 Test Merchant",
    )
    other_merchant = one(
        "INSERT INTO app.merchants (merchant_ref, display_name) VALUES (:r, :n) RETURNING id",
        r="M-B04-OTHER",
        n="B04 Other Merchant",
    )
    courier = one("INSERT INTO app.couriers (courier_ref, display_name) VALUES ('CR-1', 'Courier') RETURNING id")
    source = one(
        "INSERT INTO app.sources (merchant_id, kind, name) VALUES (:m, 'order', 'order-csv') RETURNING id",
        m=merchant,
    )
    parcel = one(
        "INSERT INTO app.parcels (merchant_id, courier_id, parcel_ref) VALUES (:m, :c, 'P-1042') RETURNING id",
        m=merchant,
        c=courier,
    )
    other_parcel = one(
        "INSERT INTO app.parcels (merchant_id, courier_id, parcel_ref) VALUES (:m, :c, 'P-9999') RETURNING id",
        m=other_merchant,
        c=courier,
    )
    user = one("INSERT INTO app.users (username, display_name) VALUES ('analyst-b04', 'Analyst') RETURNING id")
    return Seed(
        merchant_id=merchant,
        other_merchant_id=other_merchant,
        courier_id=courier,
        source_id=source,
        parcel_id=parcel,
        other_parcel_id=other_parcel,
        user_id=user,
    )
