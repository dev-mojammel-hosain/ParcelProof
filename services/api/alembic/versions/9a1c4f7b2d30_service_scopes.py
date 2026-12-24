"""Service scopes on machine credentials

Revision ID: 9a1c4f7b2d30
Revises: bcf44cc3e960
Create Date: 2026-12-24

B05 needs machine authentication with an explicit allowlist (M-12). The B04
`source_credentials` table already binds a merchant, a source, a courier and a
secret hash, so this revision extends it rather than adding a second credential
table (D-046). Three changes:

* `kind` distinguishes a data feed from an automation caller;
* `allowed_operations` is the authorization: the exact operations a caller may
  invoke, and nothing else;
* `courier_id` becomes nullable, because an automation caller has no courier,
  while a source credential still must name one.
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "9a1c4f7b2d30"
down_revision: str | None = "bcf44cc3e960"
branch_labels: str | None = None
depends_on: str | None = None


def upgrade() -> None:
    op.add_column(
        "source_credentials",
        sa.Column("kind", sa.Text(), nullable=False, server_default="source"),
        schema="app",
    )
    op.add_column(
        "source_credentials",
        sa.Column("allowed_operations", postgresql.ARRAY(sa.Text()), nullable=True),
        schema="app",
    )
    # Existing rows predate scopes; they get an empty list and are then rejected by
    # the non-empty check, which is the honest outcome: they were never scoped.
    op.execute("UPDATE app.source_credentials SET allowed_operations = ARRAY[]::text[]")
    op.alter_column("source_credentials", "allowed_operations", nullable=False, schema="app")
    op.alter_column("source_credentials", "courier_id", nullable=True, schema="app")

    op.create_check_constraint(
        op.f("ck_source_credentials_kind_enum"),
        "source_credentials",
        "kind IN ('source', 'automation')",
        schema="app",
    )
    op.create_check_constraint(
        op.f("ck_source_credentials_scope_not_empty"),
        "source_credentials",
        "cardinality(allowed_operations) >= 1",
        schema="app",
    )
    op.create_check_constraint(
        op.f("ck_source_credentials_source_has_courier"),
        "source_credentials",
        "kind <> 'source' OR courier_id IS NOT NULL",
        schema="app",
    )
    op.create_check_constraint(
        op.f("ck_source_credentials_no_human_only_operations"),
        "source_credentials",
        "NOT (allowed_operations && ARRAY['draft.decide', 'history.export']::text[])",
        schema="app",
    )


def downgrade() -> None:
    for name in (
        "no_human_only_operations",
        "source_has_courier",
        "scope_not_empty",
        "kind_enum",
    ):
        op.drop_constraint(op.f(f"ck_source_credentials_{name}"), "source_credentials", schema="app")

    # Restoring NOT NULL would fail if an automation credential exists; the
    # downgrade therefore removes them first, which is what "no automation
    # credentials" means for the previous revision.
    op.execute("DELETE FROM app.source_credentials WHERE kind = 'automation'")
    op.alter_column("source_credentials", "courier_id", nullable=False, schema="app")
    op.drop_column("source_credentials", "allowed_operations", schema="app")
    op.drop_column("source_credentials", "kind", schema="app")
