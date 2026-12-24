"""Alembic environment (B04).

Two things differ from the default template:

* the URL comes from the application's validated settings, never from the ini
  file, so there is one description of the database and no second credential to
  keep in step;
* the version table lives in the `app` schema, so the runtime identity can read
  the applied revision for readiness (D-039).
"""

from __future__ import annotations

import os
from logging.config import fileConfig

from alembic import context
from sqlalchemy import pool
from sqlalchemy.engine import Connection

from app.config import Settings
from app.db.base import SCHEMA
from app.db.models import Base

config = context.config

if config.config_file_name is not None:
    fileConfig(config.config_file_name)

target_metadata = Base.metadata

#: The migrator is a member of this role with INHERIT FALSE, so it must SET ROLE
#: before creating anything; the objects then belong to the owner.
MIGRATION_ROLE = os.environ.get("PARCELPROOF_MIGRATION_ROLE", "parcelproof_owner").strip()


def _include_object(obj, name, type_, reflected, compare_to) -> bool:
    """Only manage objects in the `app` schema."""
    if type_ == "table":
        return obj.schema == SCHEMA
    return True


def _configure(**kwargs) -> None:
    context.configure(
        target_metadata=target_metadata,
        include_schemas=True,
        include_object=_include_object,
        compare_type=True,
        version_table_schema=SCHEMA,
        **kwargs,
    )


def run_migrations_offline() -> None:
    """Emit SQL without a connection (used to review a migration)."""
    settings = Settings.from_env(os.environ)
    _configure(
        url=settings.database_url().render_as_string(hide_password=False),
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
    )
    with context.begin_transaction():
        context.run_migrations()


def _run(connection: Connection) -> None:
    if MIGRATION_ROLE:
        connection.exec_driver_sql(f'SET ROLE "{MIGRATION_ROLE}"')
    # A clean database has no `app` schema yet, and Alembic creates its version
    # table before any migration runs, so the schema is bootstrapped here. It is
    # committed immediately: otherwise it would sit in an implicit transaction
    # that is discarded when the connection closes.
    connection.exec_driver_sql(f"CREATE SCHEMA IF NOT EXISTS {SCHEMA}")
    connection.commit()
    _configure(connection=connection)
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    settings = Settings.from_env(os.environ)
    from sqlalchemy import create_engine

    engine = create_engine(settings.database_url(), poolclass=pool.NullPool)
    with engine.connect() as connection:
        _run(connection)
    engine.dispose()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
