"""B04 — the privilege matrix, asserted from every side.

This is the B02 carry-forward: the earlier denial tests used a representative
``app.b02_probe_audit`` fixture. These tests use the **real** ``audit``,
``source_events`` and ``receipts`` tables, and they first prove the relation
resolves, so a permission denial can never be confused with a missing table.

Every denial asserts SQLSTATE ``42501`` (insufficient privilege). A denial that
actually came from ``42P01`` (undefined table) would fail the test.
"""

from __future__ import annotations

import pytest
from sqlalchemy import TextClause, text
from sqlalchemy.engine import Connection
from sqlalchemy.exc import DBAPIError

from tests.db_support import engine_for, rolled_back

INSUFFICIENT_PRIVILEGE = "42501"
UNDEFINED_TABLE = "42P01"

IMMUTABLE_TABLES = ("audit", "source_events", "receipts")
#: Tables the runtime identity must be able to read but never rewrite.
RUNTIME_READABLE = (*IMMUTABLE_TABLES, "calculations", "decisions", "cases", "parcels", "merchants")


def table_sql(template: str, table: str) -> TextClause:
    """Build a test statement for one table.

    `table` always comes from a module-level constant, never from input, so the
    interpolation is not an injection vector.
    """
    return text(template.format(table=table))


#: One mutable column per immutable table, so the UPDATE probe is a literal.
UPDATE_TEMPLATES = {
    "audit": "UPDATE app.{table} SET reason = 'x'",
    "source_events": "UPDATE app.{table} SET origin = 'manual'",
    "receipts": "UPDATE app.{table} SET destination = 'x'",
}


def _sqlstate(error: DBAPIError) -> str | None:
    return getattr(getattr(error, "orig", None), "sqlstate", None)


def assert_denied(connection: Connection, statement: TextClause, *, what: str) -> None:
    with pytest.raises(DBAPIError) as caught:
        connection.execute(statement)
        connection.rollback()
    actual = _sqlstate(caught.value)
    assert actual == INSUFFICIENT_PRIVILEGE, f"{what}: expected 42501, saw {actual}: {caught.value}"


@pytest.mark.parametrize("table", IMMUTABLE_TABLES)
def test_each_immutable_table_exists_and_resolves(table: str) -> None:
    with rolled_back("owner") as connection:
        # A missing relation would make every denial below meaningless.
        resolved = connection.execute(text("SELECT to_regclass(:name)"), {"name": f"app.{table}"}).scalar_one()
        assert resolved is not None, f"app.{table} does not exist"


@pytest.mark.parametrize("table", IMMUTABLE_TABLES)
def test_the_runtime_role_can_read_the_real_table(table: str) -> None:
    with rolled_back("app") as connection:
        rows = connection.execute(table_sql("SELECT count(*) FROM app.{table}", table)).scalar_one()
        assert rows >= 0


@pytest.mark.parametrize("table", IMMUTABLE_TABLES)
def test_the_runtime_role_cannot_update_the_real_table(table: str) -> None:
    with rolled_back("app") as connection:
        assert_denied(
            connection,
            table_sql(UPDATE_TEMPLATES[table], table),
            what=f"UPDATE app.{table} as parcelproof_app",
        )


@pytest.mark.parametrize("table", IMMUTABLE_TABLES)
def test_the_runtime_role_cannot_delete_from_the_real_table(table: str) -> None:
    with rolled_back("app") as connection:
        assert_denied(
            connection,
            table_sql("DELETE FROM app.{table}", table),
            what=f"DELETE app.{table} as parcelproof_app",
        )


@pytest.mark.parametrize("table", RUNTIME_READABLE)
def test_the_runtime_role_can_select_every_documented_table(table: str) -> None:
    with rolled_back("app") as connection:
        assert connection.execute(table_sql("SELECT count(*) FROM app.{table}", table)).scalar_one() >= 0


def test_the_runtime_role_cannot_create_objects() -> None:
    with rolled_back("app") as connection:
        assert_denied(
            connection,
            text("CREATE TABLE app.b04_should_not_exist (id int)"),
            what="DDL as parcelproof_app",
        )


@pytest.mark.parametrize("table", IMMUTABLE_TABLES)
def test_the_runtime_role_cannot_alter_or_reown(table: str) -> None:
    with rolled_back("app") as connection:
        assert_denied(
            connection,
            table_sql("ALTER TABLE app.{table} OWNER TO parcelproof_app", table),
            what=f"ownership change on app.{table}",
        )


def test_the_maintenance_role_reads_but_does_not_write() -> None:
    with rolled_back("maint") as connection:
        for table in IMMUTABLE_TABLES:
            assert connection.execute(table_sql("SELECT count(*) FROM app.{table}", table)).scalar_one() >= 0

        assert_denied(
            connection,
            text(
                "INSERT INTO app.audit (merchant_id, actor_kind, action) VALUES "
                "(gen_random_uuid(), 'service', 'sneaky')"
            ),
            what="INSERT as parcelproof_maint",
        )


def test_the_maintenance_role_cannot_delete_evidence_yet() -> None:
    # Retention grants DELETE explicitly per table in B24; until then the
    # maintenance identity is read-only.
    with rolled_back("maint") as connection:
        assert_denied(
            connection,
            text("DELETE FROM app.source_events"),
            what="DELETE as parcelproof_maint",
        )


def test_the_n8n_identity_cannot_read_application_tables() -> None:
    engine = engine_for("n8n")
    try:
        with pytest.raises(DBAPIError) as caught, engine.connect() as connection:
            connection.execute(text("SELECT count(*) FROM app.audit")).scalar_one()
    finally:
        engine.dispose()

    actual = _sqlstate(caught.value)
    detail = str(caught.value)
    # A CONNECT-time refusal carries no statement SQLSTATE, so the server text is
    # the evidence. Either way the refusal must be a privilege decision, never a
    # missing relation.
    assert actual in {INSUFFICIENT_PRIVILEGE, None}, f"unexpected SQLSTATE {actual}: {detail}"
    assert "permission denied for database" in detail, detail
    assert "does not exist" not in detail


def test_no_runtime_role_owns_an_app_table() -> None:
    with rolled_back("owner") as connection:
        rows = connection.execute(
            text("SELECT tablename || ':' || tableowner FROM pg_tables WHERE schemaname = 'app' ORDER BY tablename")
        ).scalars()
        owners = {row.split(":", 1)[1] for row in rows}

    assert owners == {"parcelproof_owner"}, f"unexpected table owners: {sorted(owners)}"
