"""B04 — every invariant that the database enforces, probed directly.

Each test runs inside a transaction that is rolled back (see `db_support`), so
the sandbox database is untouched. A SQLSTATE is asserted rather than "an error
happened": 23505 unique, 23514 check, 23503 foreign key, 23P01 exclusion. That
distinction is what proves the *intended* rule fired and not, say, a missing
column.
"""

from __future__ import annotations

import os
import uuid
from collections.abc import Iterator
from contextlib import contextmanager

import pytest
from sqlalchemy import text
from sqlalchemy.engine import Connection
from sqlalchemy.exc import DBAPIError

from tests.db_support import Seed, rolled_back, seed_minimal

UNIQUE = "23505"
CHECK = "23514"
FOREIGN_KEY = "23503"
EXCLUSION = "23P01"

EXPECTED_TABLES = {
    "actions",
    "agreements",
    "audit",
    "calculations",
    "cases",
    "commands",
    "conflicts",
    "couriers",
    "decisions",
    "drafts",
    "evidence_heads",
    "import_rows",
    "imports",
    "incidents",
    "jobs",
    "memberships",
    "merchants",
    "messages",
    "model_registry",
    "parcels",
    "predictions",
    "receipts",
    "retention_runs",
    "sessions",
    "source_credentials",
    "source_events",
    "sources",
    "users",
}


@pytest.fixture
def db() -> Iterator[tuple[Connection, Seed]]:
    with rolled_back("owner") as connection:
        yield connection, seed_minimal(connection)


@contextmanager
def savepoint(connection: Connection):
    """A savepoint, so a rejected statement does not abort the whole test."""
    nested = connection.begin_nested()
    try:
        yield
    finally:
        if nested.is_active:
            nested.rollback()


def assert_rejected(connection: Connection, sql: str, params: dict, *, sqlstate: str, what: str) -> None:
    with savepoint(connection), pytest.raises(DBAPIError) as caught:
        connection.execute(text(sql), params)
    actual = getattr(getattr(caught.value, "orig", None), "sqlstate", None)
    assert actual == sqlstate, f"{what}: expected SQLSTATE {sqlstate}, saw {actual}"


def one(connection: Connection, sql: str, **params: object):
    return connection.execute(text(sql), params).scalar_one()


def make_case(
    connection: Connection, seed: Seed, merchant: uuid.UUID | None = None, parcel: uuid.UUID | None = None
) -> uuid.UUID:
    return one(
        connection,
        "INSERT INTO app.cases (merchant_id, parcel_id, public_ref) VALUES (:m, :p, :ref) RETURNING id",
        m=merchant or seed.merchant_id,
        p=parcel or seed.parcel_id,
        ref=f"C-{uuid.uuid4().hex[:8]}",
    )


def make_event(
    connection: Connection,
    seed: Seed,
    *,
    slot: str = "order",
    line_ref: str | None = None,
    external_id: str | None = None,
    version: int = 1,
    total: int | None = 150_000,
    collected: int | None = None,
    paid: int | None = None,
    delivery_kind: str | None = None,
    partial_approved: bool | None = None,
) -> uuid.UUID:
    return one(
        connection,
        """
        INSERT INTO app.source_events (
            merchant_id, source_id, courier_id, parcel_id, external_id, slot_kind,
            slot_line_ref, source_version, facts_digest, payload_digest, facts, origin,
            total_minor, collected_minor, paid_minor, delivery_kind, partial_approved
        ) VALUES (
            :merchant, :source, :courier, :parcel, :external, :slot,
            :line_ref, :version, 'facts', 'payload', '{}'::jsonb, 'import',
            :total, :collected, :paid, :delivery_kind, :partial
        ) RETURNING id
        """,
        merchant=seed.merchant_id,
        source=seed.source_id,
        courier=seed.courier_id,
        parcel=seed.parcel_id,
        external=external_id or f"e-{uuid.uuid4().hex[:8]}",
        slot=slot,
        line_ref=line_ref,
        version=version,
        total=total,
        collected=collected,
        paid=paid,
        delivery_kind=delivery_kind,
        partial=partial_approved,
    )


def test_every_expected_table_exists(db: tuple[Connection, Seed]) -> None:
    connection, _ = db
    rows = connection.execute(text("SELECT tablename FROM pg_tables WHERE schemaname = 'app'")).scalars()
    present = set(rows)

    assert present >= EXPECTED_TABLES, f"missing: {sorted(EXPECTED_TABLES - present)}"
    # 28 business tables plus Alembic's version table.
    assert len(present) == len(EXPECTED_TABLES) + 1


def test_the_version_table_lives_in_the_app_schema(db: tuple[Connection, Seed]) -> None:
    connection, _ = db
    revision = one(connection, "SELECT version_num FROM app.alembic_version")
    assert revision

    expected = (os.environ.get("PARCELPROOF_EXPECTED_SCHEMA_REVISION") or "").strip()
    if expected:
        assert revision == expected, "the running code and the database disagree (D-039)"


def test_a_case_cannot_reference_another_merchants_parcel(db: tuple[Connection, Seed]) -> None:
    connection, seed = db

    assert_rejected(
        connection,
        "INSERT INTO app.cases (merchant_id, parcel_id, public_ref) VALUES (:m, :p, 'C-cross')",
        {"m": seed.other_merchant_id, "p": seed.parcel_id},
        sqlstate=FOREIGN_KEY,
        what="compound merchant key must reject a cross-merchant parcel",
    )


def test_parcel_identity_is_unique_per_merchant_and_courier(db: tuple[Connection, Seed]) -> None:
    connection, seed = db

    assert_rejected(
        connection,
        "INSERT INTO app.parcels (merchant_id, courier_id, parcel_ref) VALUES (:m, :c, 'P-1042')",
        {"m": seed.merchant_id, "c": seed.courier_id},
        sqlstate=UNIQUE,
        what="duplicate parcel identity",
    )


def test_a_source_event_is_unique_per_merchant_source_and_external_id(db: tuple[Connection, Seed]) -> None:
    connection, seed = db
    make_event(connection, seed, external_id="dup-1")

    assert_rejected(
        connection,
        """
        INSERT INTO app.source_events (
            merchant_id, source_id, courier_id, parcel_id, external_id, slot_kind,
            source_version, facts_digest, payload_digest, facts, origin, total_minor
        ) VALUES (:m, :s, :c, :p, 'dup-1', 'order', 1, 'f', 'p', '{}'::jsonb, 'import', 1000)
        """,
        {"m": seed.merchant_id, "s": seed.source_id, "c": seed.courier_id, "p": seed.parcel_id},
        sqlstate=UNIQUE,
        what="replayed external id",
    )


@pytest.mark.parametrize("amount", [-1, 1_000_000_001])
def test_money_outside_the_documented_range_is_rejected(db: tuple[Connection, Seed], amount: int) -> None:
    connection, seed = db

    assert_rejected(
        connection,
        """
        INSERT INTO app.source_events (
            merchant_id, source_id, courier_id, parcel_id, external_id, slot_kind,
            source_version, facts_digest, payload_digest, facts, origin, total_minor
        ) VALUES (:m, :s, :c, :p, :e, 'order', 1, 'f', 'p', '{}'::jsonb, 'import', :amount)
        """,
        {
            "m": seed.merchant_id,
            "s": seed.source_id,
            "c": seed.courier_id,
            "p": seed.parcel_id,
            "e": f"e-{amount}",
            "amount": amount,
        },
        sqlstate=CHECK,
        what=f"order total {amount}",
    )


def test_only_a_payout_slot_may_carry_a_line_reference(db: tuple[Connection, Seed]) -> None:
    connection, seed = db

    assert_rejected(
        connection,
        """
        INSERT INTO app.source_events (
            merchant_id, source_id, courier_id, parcel_id, external_id, slot_kind,
            slot_line_ref, source_version, facts_digest, payload_digest, facts, origin, total_minor
        ) VALUES (:m, :s, :c, :p, 'e-line', 'order', 'L-57', 1, 'f', 'p', '{}'::jsonb, 'import', 1000)
        """,
        {"m": seed.merchant_id, "s": seed.source_id, "c": seed.courier_id, "p": seed.parcel_id},
        sqlstate=CHECK,
        what="order slot with a line reference",
    )


def test_each_slot_kind_carries_only_its_own_facts(db: tuple[Connection, Seed]) -> None:
    connection, seed = db
    params = {
        "m": seed.merchant_id,
        "s": seed.source_id,
        "c": seed.courier_id,
        "p": seed.parcel_id,
    }

    assert_rejected(
        connection,
        """
        INSERT INTO app.source_events (
            merchant_id, source_id, courier_id, parcel_id, external_id, slot_kind,
            source_version, facts_digest, payload_digest, facts, origin
        ) VALUES (:m, :s, :c, :p, 'e-order-empty', 'order', 1, 'f', 'p', '{}'::jsonb, 'import')
        """,
        params,
        sqlstate=CHECK,
        what="order slot without total_minor",
    )

    assert_rejected(
        connection,
        """
        INSERT INTO app.source_events (
            merchant_id, source_id, courier_id, parcel_id, external_id, slot_kind,
            source_version, facts_digest, payload_digest, facts, origin, paid_minor
        ) VALUES (:m, :s, :c, :p, 'e-payout-no-line', 'payout', 1, 'f', 'p', '{}'::jsonb, 'import', 73000)
        """,
        params,
        sqlstate=CHECK,
        what="payout slot without a line reference",
    )


def test_partial_approval_belongs_only_to_a_partial_delivery(db: tuple[Connection, Seed]) -> None:
    connection, seed = db

    assert_rejected(
        connection,
        """
        INSERT INTO app.source_events (
            merchant_id, source_id, courier_id, parcel_id, external_id, slot_kind,
            source_version, facts_digest, payload_digest, facts, origin,
            collected_minor, delivery_kind, partial_approved
        ) VALUES (:m, :s, :c, :p, 'e-full-with-flag', 'delivery', 1, 'f', 'p', '{}'::jsonb,
                  'delivery_api', 90000, 'full', true)
        """,
        {"m": seed.merchant_id, "s": seed.source_id, "c": seed.courier_id, "p": seed.parcel_id},
        sqlstate=CHECK,
        what="full delivery carrying a partial-approval flag",
    )


def test_an_agreement_interval_must_advance(db: tuple[Connection, Seed]) -> None:
    connection, seed = db

    assert_rejected(
        connection,
        """
        INSERT INTO app.agreements (
            merchant_id, courier_id, version, mode, fee_minor,
            effective_start, effective_end, policy_ref
        ) VALUES (:m, :c, 1, 'NET', 7000, '2026-06-01T00:00:00Z', '2026-06-01T00:00:00Z', 'POL-1')
        """,
        {"m": seed.merchant_id, "c": seed.courier_id},
        sqlstate=CHECK,
        what="zero-length agreement interval",
    )


def test_an_agreement_fee_is_bounded(db: tuple[Connection, Seed]) -> None:
    connection, seed = db

    assert_rejected(
        connection,
        """
        INSERT INTO app.agreements (
            merchant_id, courier_id, version, mode, fee_minor,
            effective_start, effective_end, policy_ref
        ) VALUES (:m, :c, 1, 'NET', 1000000001, '2026-01-01T00:00:00Z', '2026-06-01T00:00:00Z', 'POL-1')
        """,
        {"m": seed.merchant_id, "c": seed.courier_id},
        sqlstate=CHECK,
        what="agreement fee above the cap",
    )


def test_overlapping_agreements_are_rejected_by_the_exclusion_constraint(db: tuple[Connection, Seed]) -> None:
    connection, seed = db
    insert = """
        INSERT INTO app.agreements (
            merchant_id, courier_id, version, mode, fee_minor,
            effective_start, effective_end, policy_ref
        ) VALUES (:m, :c, :v, :mode, 7000, :start, :end, 'POL-1')
    """
    connection.execute(
        text(insert),
        {
            "m": seed.merchant_id,
            "c": seed.courier_id,
            "v": 1,
            "mode": "NET",
            "start": "2026-01-01T00:00:00Z",
            "end": "2026-06-01T00:00:00Z",
        },
    )

    # A second agreement covering any part of the same window is refused, even
    # under another mode: TDD section 4 says never to choose between overlaps.
    assert_rejected(
        connection,
        insert,
        {
            "m": seed.merchant_id,
            "c": seed.courier_id,
            "v": 2,
            "mode": "INVOICED",
            "start": "2026-05-01T00:00:00Z",
            "end": "2026-12-01T00:00:00Z",
        },
        sqlstate=EXCLUSION,
        what="overlapping agreement windows",
    )


def test_a_parcel_has_exactly_one_case(db: tuple[Connection, Seed]) -> None:
    connection, seed = db
    make_case(connection, seed)

    assert_rejected(
        connection,
        "INSERT INTO app.cases (merchant_id, parcel_id, public_ref) VALUES (:m, :p, 'C-second')",
        {"m": seed.merchant_id, "p": seed.parcel_id},
        sqlstate=UNIQUE,
        what="second case for one parcel",
    )


def test_only_one_pending_draft_per_case(db: tuple[Connection, Seed]) -> None:
    connection, seed = db
    case = make_case(connection, seed)
    insert = """
        INSERT INTO app.drafts (merchant_id, case_id, case_revision, author_user_id, body, expires_at)
        VALUES (:m, :case, 1, :u, 'Please check P-1042.', now() + interval '24 hours')
    """
    connection.execute(text(insert), {"m": seed.merchant_id, "case": case, "u": seed.user_id})

    assert_rejected(
        connection,
        insert,
        {"m": seed.merchant_id, "case": case, "u": seed.user_id},
        sqlstate=UNIQUE,
        what="second pending draft for one case",
    )


def test_a_non_pending_draft_does_not_block_a_new_one(db: tuple[Connection, Seed]) -> None:
    connection, seed = db
    case = make_case(connection, seed)
    draft = one(
        connection,
        """
        INSERT INTO app.drafts (merchant_id, case_id, case_revision, author_user_id, body, expires_at)
        VALUES (:m, :case, 1, :u, 'First body.', now() + interval '24 hours') RETURNING id
        """,
        m=seed.merchant_id,
        case=case,
        u=seed.user_id,
    )
    connection.execute(text("UPDATE app.drafts SET state = 'expired' WHERE id = :id"), {"id": draft})

    # The partial index only constrains pending drafts, so resubmission works.
    second = one(
        connection,
        """
        INSERT INTO app.drafts (merchant_id, case_id, case_revision, author_user_id, body, expires_at,
                                prior_draft_id)
        VALUES (:m, :case, 1, :u, 'Second body.', now() + interval '24 hours', :prior) RETURNING id
        """,
        m=seed.merchant_id,
        case=case,
        u=seed.user_id,
        prior=draft,
    )
    assert second != draft


def make_draft(connection: Connection, seed: Seed, case: uuid.UUID, state: str = "pending") -> uuid.UUID:
    return one(
        connection,
        """
        INSERT INTO app.drafts (merchant_id, case_id, case_revision, author_user_id, body, expires_at, state)
        VALUES (:m, :case, 1, :u, 'Please check P-1042.', now() + interval '24 hours', :state)
        RETURNING id
        """,
        m=seed.merchant_id,
        case=case,
        u=seed.user_id,
        state=state,
    )


def make_action(
    connection: Connection, seed: Seed, case: uuid.UUID, draft: uuid.UUID, state: str = "scheduled"
) -> uuid.UUID:
    return one(
        connection,
        """
        INSERT INTO app.actions (merchant_id, case_id, draft_id, case_revision, kind, state)
        VALUES (:m, :case, :draft, 1, 'inquiry', :state) RETURNING id
        """,
        m=seed.merchant_id,
        case=case,
        draft=draft,
        state=state,
    )


def test_one_terminal_decision_per_draft(db: tuple[Connection, Seed]) -> None:
    connection, seed = db
    case = make_case(connection, seed)
    draft = make_draft(connection, seed, case)
    insert = """
        INSERT INTO app.decisions (merchant_id, draft_id, case_id, case_revision, reviewer_user_id, decision, reason)
        VALUES (:m, :draft, :case, 1, :u, 'approve', 'Verified L-57 v2')
    """
    connection.execute(text(insert), {"m": seed.merchant_id, "draft": draft, "case": case, "u": seed.user_id})

    assert_rejected(
        connection,
        insert,
        {"m": seed.merchant_id, "draft": draft, "case": case, "u": seed.user_id},
        sqlstate=UNIQUE,
        what="second decision on one draft",
    )


def test_one_receipt_per_action(db: tuple[Connection, Seed]) -> None:
    connection, seed = db
    case = make_case(connection, seed)
    draft = make_draft(connection, seed, case)
    action = make_action(connection, seed, case, draft)
    insert = """
        INSERT INTO app.receipts (merchant_id, action_id, case_id, case_revision, kind, destination, body_digest)
        VALUES (:m, :action, :case, 1, 'inquiry', 'simulator', 'digest')
    """
    connection.execute(text(insert), {"m": seed.merchant_id, "action": action, "case": case})

    assert_rejected(
        connection,
        insert,
        {"m": seed.merchant_id, "action": action, "case": case},
        sqlstate=UNIQUE,
        what="second receipt for one action",
    )


def test_one_receipt_per_case_revision_and_kind(db: tuple[Connection, Seed]) -> None:
    connection, seed = db
    case = make_case(connection, seed)
    draft = make_draft(connection, seed, case)
    first = make_action(connection, seed, case, draft)
    connection.execute(text("UPDATE app.actions SET state = 'cancelled' WHERE id = :id"), {"id": first})
    second = make_action(connection, seed, case, draft)
    insert = """
        INSERT INTO app.receipts (merchant_id, action_id, case_id, case_revision, kind, destination, body_digest)
        VALUES (:m, :action, :case, 1, 'inquiry', 'simulator', 'digest')
    """
    connection.execute(text(insert), {"m": seed.merchant_id, "action": first, "case": case})

    assert_rejected(
        connection,
        insert,
        {"m": seed.merchant_id, "action": second, "case": case},
        sqlstate=UNIQUE,
        what="second receipt for the same case revision",
    )


def test_only_one_live_action_per_case_revision(db: tuple[Connection, Seed]) -> None:
    connection, seed = db
    case = make_case(connection, seed)
    draft = make_draft(connection, seed, case)
    make_action(connection, seed, case, draft)

    assert_rejected(
        connection,
        """
        INSERT INTO app.actions (merchant_id, case_id, draft_id, case_revision, kind, state)
        VALUES (:m, :case, :draft, 1, 'inquiry', 'scheduled')
        """,
        {"m": seed.merchant_id, "case": case, "draft": draft},
        sqlstate=UNIQUE,
        what="second scheduled inquiry for one revision",
    )


def test_a_command_is_unique_per_actor_operation_and_key(db: tuple[Connection, Seed]) -> None:
    connection, seed = db
    insert = """
        INSERT INTO app.commands (
            merchant_id, actor_kind, actor_id, operation, idempotency_key, request_digest, status, completed_at
        ) VALUES (:m, 'user', :u, 'draft.submit', 'key-1', 'digest-1', 'succeeded', now())
    """
    params = {"m": seed.merchant_id, "u": seed.user_id}
    connection.execute(text(insert), params)

    assert_rejected(connection, insert, params, sqlstate=UNIQUE, what="replayed idempotency key")


def test_a_leased_job_must_carry_its_lease(db: tuple[Connection, Seed]) -> None:
    connection, seed = db

    assert_rejected(
        connection,
        """
        INSERT INTO app.jobs (merchant_id, job_key, kind, state, due_at)
        VALUES (:m, 'calc/C-1/1', 'calc', 'leased', now())
        """,
        {"m": seed.merchant_id},
        sqlstate=CHECK,
        what="leased job without a lease token",
    )


def test_a_job_cannot_exceed_its_attempt_budget(db: tuple[Connection, Seed]) -> None:
    connection, seed = db

    assert_rejected(
        connection,
        """
        INSERT INTO app.jobs (merchant_id, job_key, kind, attempt, max_attempts, due_at)
        VALUES (:m, 'calc/C-2/1', 'calc', 5, 4, now())
        """,
        {"m": seed.merchant_id},
        sqlstate=CHECK,
        what="attempt above max_attempts",
    )


def test_a_job_key_is_unique_per_merchant(db: tuple[Connection, Seed]) -> None:
    connection, seed = db
    insert = "INSERT INTO app.jobs (merchant_id, job_key, kind, due_at) VALUES (:m, 'calc/C-3/1', 'calc', now())"
    connection.execute(text(insert), {"m": seed.merchant_id})

    assert_rejected(connection, insert, {"m": seed.merchant_id}, sqlstate=UNIQUE, what="duplicate job key")


def test_matched_requires_a_zero_delta(db: tuple[Connection, Seed]) -> None:
    connection, seed = db
    case = make_case(connection, seed)
    insert = """
        INSERT INTO app.calculations (
            merchant_id, case_id, case_revision, state, rule_version, reason_code, delta_minor
        ) VALUES (:m, :case, 1, :state, 'rules-1', 'CALC_MATCHED', :delta)
    """
    params = {"m": seed.merchant_id, "case": case, "state": "MATCHED", "delta": 10_000}

    assert_rejected(connection, insert, params, sqlstate=CHECK, what="MATCHED with a non-zero delta")

    # The same row with a zero delta is accepted, so the rule is not over-broad.
    connection.execute(text(insert), {**params, "delta": 0})


def test_a_case_has_one_calculation_per_revision(db: tuple[Connection, Seed]) -> None:
    connection, seed = db
    case = make_case(connection, seed)
    insert = """
        INSERT INTO app.calculations (
            merchant_id, case_id, case_revision, state, rule_version, reason_code, delta_minor
        ) VALUES (:m, :case, 1, 'REVIEW', 'rules-1', 'CALC_SHORT', 10000)
    """
    connection.execute(text(insert), {"m": seed.merchant_id, "case": case})

    assert_rejected(
        connection,
        insert,
        {"m": seed.merchant_id, "case": case},
        sqlstate=UNIQUE,
        what="second calculation for one revision",
    )


def test_evidence_head_is_unique_per_slot(db: tuple[Connection, Seed]) -> None:
    connection, seed = db
    event = make_event(connection, seed)
    insert = """
        INSERT INTO app.evidence_heads (
            merchant_id, parcel_id, slot_kind, slot_line_ref, accepted_event_id, accepted_version
        ) VALUES (:m, :p, 'order', NULL, :event, 1)
    """
    params = {"m": seed.merchant_id, "p": seed.parcel_id, "event": event}
    connection.execute(text(insert), params)

    assert_rejected(connection, insert, params, sqlstate=UNIQUE, what="second order head for one parcel")


def test_a_resolved_conflict_records_everything(db: tuple[Connection, Seed]) -> None:
    connection, seed = db
    event = make_event(connection, seed)

    assert_rejected(
        connection,
        """
        INSERT INTO app.conflicts (merchant_id, parcel_id, slot_kind, disputed_event_id, reason, state)
        VALUES (:m, :p, 'order', :event, 'EVIDENCE_CONFLICT', 'resolved')
        """,
        {"m": seed.merchant_id, "p": seed.parcel_id, "event": event},
        sqlstate=CHECK,
        what="resolved conflict without resolution detail",
    )


def test_only_one_open_conflict_per_slot(db: tuple[Connection, Seed]) -> None:
    connection, seed = db
    event = make_event(connection, seed)
    insert = """
        INSERT INTO app.conflicts (merchant_id, parcel_id, slot_kind, disputed_event_id, reason)
        VALUES (:m, :p, 'order', :event, 'EVIDENCE_CONFLICT')
    """
    params = {"m": seed.merchant_id, "p": seed.parcel_id, "event": event}
    connection.execute(text(insert), params)

    assert_rejected(connection, insert, params, sqlstate=UNIQUE, what="second open conflict")


def test_only_one_model_can_be_active(db: tuple[Connection, Seed]) -> None:
    connection, _ = db
    connection.execute(
        text("INSERT INTO app.model_registry (model_id, status, activated_at) VALUES ('model-a', 'active', now())")
    )

    assert_rejected(
        connection,
        "INSERT INTO app.model_registry (model_id, status, activated_at) VALUES ('model-b', 'active', now())",
        {},
        sqlstate=UNIQUE,
        what="second active model",
    )


def test_an_accepted_import_row_must_link_its_event(db: tuple[Connection, Seed]) -> None:
    connection, seed = db
    import_id = one(
        connection,
        """
        INSERT INTO app.imports (merchant_id, source_id, file_name, file_digest, parser_version, row_count)
        VALUES (:m, :s, 'orders.csv', 'sha256', 'v1', 1) RETURNING id
        """,
        m=seed.merchant_id,
        s=seed.source_id,
    )

    assert_rejected(
        connection,
        """
        INSERT INTO app.import_rows (merchant_id, import_id, row_number, outcome, parcel_ref)
        VALUES (:m, :import, 1, 'accepted', 'P-1042')
        """,
        {"m": seed.merchant_id, "import": import_id},
        sqlstate=CHECK,
        what="accepted row without an event link",
    )


def test_a_terminal_retention_run_records_when_it_finished(db: tuple[Connection, Seed]) -> None:
    connection, seed = db

    assert_rejected(
        connection,
        "INSERT INTO app.retention_runs (merchant_id, status) VALUES (:m, 'completed')",
        {"m": seed.merchant_id},
        sqlstate=CHECK,
        what="completed retention run without a finish time",
    )


def test_the_required_indexes_exist(db: tuple[Connection, Seed]) -> None:
    connection, _ = db
    rows = connection.execute(text("SELECT indexname FROM pg_indexes WHERE schemaname = 'app'")).scalars()
    present = set(rows)

    for name in (
        "uq_drafts_one_pending_per_case",
        "uq_evidence_heads_slot_no_line",
        "uq_evidence_heads_slot_with_line",
        "uq_conflicts_open_slot_no_line",
        "uq_actions_live_per_revision",
        "uq_model_registry_single_active",
        "ix_jobs_pending_due",
        "ix_jobs_lease_expiry",
        "ix_cases_queue",
        "ix_cases_ageing",
        "ix_source_events_slot_version",
        "ix_audit_case_sequence",
        "ex_agreements_no_overlap",
        "uq_source_events_external_id",
    ):
        assert name in present, f"missing index: {name}"


def test_audit_ids_are_monotonic(db: tuple[Connection, Seed]) -> None:
    connection, seed = db
    insert = "INSERT INTO app.audit (merchant_id, actor_kind, action) VALUES (:m, 'service', :action) RETURNING id"

    first = one(connection, insert, m=seed.merchant_id, action="first")
    second = one(connection, insert, m=seed.merchant_id, action="second")

    assert second > first
