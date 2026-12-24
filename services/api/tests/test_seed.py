"""Seeding the sandbox identities is safe to repeat (B05, scenario 26).

The seeder runs through its real code path, but with a private namespace and
private names, so the test neither depends on nor disturbs the developer's own
`npm run seed` rows.
"""

from __future__ import annotations

import os
import uuid
from collections.abc import Iterator

import pytest
from sqlalchemy import text
from sqlalchemy.orm import Session as OrmSession

from app.tools import seed as seed_tool
from tests.auth_support import owner_engine

PASSWORDS = {
    "SEED_ANALYST_PASSWORD": "seed-analyst-password",
    "SEED_REVIEWER_PASSWORD": "seed-reviewer-password",
    "SEED_LEAD_PASSWORD": "seed-lead-password",
    "SEED_MAINTAINER_PASSWORD": "seed-maintainer-password",
    "SEED_SERVICE_SECRET": "seed-service-secret-value",
}


def _cleanup(tag: str) -> None:
    engine = owner_engine()
    try:
        with engine.begin() as connection:
            statements = [
                (
                    "DELETE FROM app.sessions WHERE user_id IN (SELECT id FROM app.users WHERE username LIKE :like)",
                    {"like": f"{tag}-%"},
                ),
                (
                    "DELETE FROM app.memberships WHERE user_id IN (SELECT id FROM app.users WHERE username LIKE :like)",
                    {"like": f"{tag}-%"},
                ),
                ("DELETE FROM app.source_credentials WHERE label = :label", {"label": f"seed-cred-{tag}"}),
                ("DELETE FROM app.sources WHERE name = :name", {"name": f"seed-source-{tag}"}),
                ("DELETE FROM app.couriers WHERE courier_ref = :ref", {"ref": f"CR-{tag.upper()}"}),
                ("DELETE FROM app.users WHERE username LIKE :like", {"like": f"{tag}-%"}),
                ("DELETE FROM app.merchants WHERE merchant_ref = :ref", {"ref": f"M-{tag.upper()}"}),
            ]
            for statement, params in statements:
                connection.execute(text(statement), params)
    finally:
        engine.dispose()


@pytest.fixture
def isolated(monkeypatch: pytest.MonkeyPatch) -> Iterator[tuple[str, dict[str, str]]]:
    """Point every module constant at a private, disposable set of rows."""
    tag = f"s{uuid.uuid4().hex[:8]}"
    monkeypatch.setattr(seed_tool, "NAMESPACE", uuid.uuid4())
    monkeypatch.setattr(seed_tool, "MERCHANT_REF", f"M-{tag.upper()}")
    monkeypatch.setattr(seed_tool, "MERCHANT_NAME", "Seed Test Merchant")
    monkeypatch.setattr(seed_tool, "COURIER_REF", f"CR-{tag.upper()}")
    monkeypatch.setattr(seed_tool, "SOURCE_NAME", f"seed-source-{tag}")
    monkeypatch.setattr(seed_tool, "CREDENTIAL_LABEL", f"seed-cred-{tag}")
    monkeypatch.setattr(
        seed_tool,
        "IDENTITIES",
        tuple(
            seed_tool.Identity(f"{tag}-{role}", f"Seed {role.title()}", role, key)
            for role, key in (
                ("analyst", "SEED_ANALYST_PASSWORD"),
                ("reviewer", "SEED_REVIEWER_PASSWORD"),
                ("lead", "SEED_LEAD_PASSWORD"),
                ("maintainer", "SEED_MAINTAINER_PASSWORD"),
            )
        ),
    )
    env = dict(os.environ)
    env.update(PASSWORDS)

    yield tag, env
    _cleanup(tag)


def _snapshot(tag: str) -> dict[str, object]:
    engine = owner_engine()
    try:
        with engine.connect() as connection:
            hashes = dict(
                connection.execute(
                    text("SELECT username, password_hash FROM app.users WHERE username LIKE :like ORDER BY username"),
                    {"like": f"{tag}-%"},
                ).all()
            )
            counts = connection.execute(
                text(
                    "SELECT (SELECT count(*) FROM app.users WHERE username LIKE :like) AS users,"
                    " (SELECT count(*) FROM app.memberships WHERE user_id IN "
                    "   (SELECT id FROM app.users WHERE username LIKE :like)) AS memberships,"
                    " (SELECT count(*) FROM app.source_credentials WHERE label = :label) AS credentials"
                ),
                {"like": f"{tag}-%", "label": f"seed-cred-{tag}"},
            ).one()
        return {"hashes": hashes, "counts": tuple(counts)}
    finally:
        engine.dispose()


def test_26_seeding_twice_creates_nothing_new_and_changes_no_hash(isolated) -> None:
    tag, env = isolated
    engine = owner_engine()
    try:
        with OrmSession(engine) as db:
            first = seed_tool.seed(db, env)
            db.commit()
        after_first = _snapshot(tag)

        with OrmSession(engine) as db:
            second = seed_tool.seed(db, env)
            db.commit()
        after_second = _snapshot(tag)
    finally:
        engine.dispose()

    assert first == second
    assert after_first["counts"] == (4, 4, 1), after_first["counts"]
    assert after_second == after_first, "a repeat run must not rewrite rows"
    assert len(after_first["hashes"]) == 4


def test_26_the_seeded_credential_carries_its_scope(isolated) -> None:
    tag, env = isolated
    engine = owner_engine()
    try:
        with OrmSession(engine) as db:
            seed_tool.seed(db, env)
            db.commit()
        with engine.connect() as connection:
            operations = connection.execute(
                text("SELECT allowed_operations FROM app.source_credentials WHERE label = :label"),
                {"label": f"seed-cred-{tag}"},
            ).scalar_one()
    finally:
        engine.dispose()

    assert set(operations) == set(seed_tool.CREDENTIAL_OPERATIONS)
    assert "draft.decide" not in operations


def test_26_a_missing_secret_is_named_and_nothing_is_written(isolated) -> None:
    tag, env = isolated
    incomplete = dict(env)
    incomplete.pop("SEED_LEAD_PASSWORD")

    engine = owner_engine()
    try:
        with OrmSession(engine) as db, pytest.raises(Exception) as error:
            seed_tool.seed(db, incomplete)
    finally:
        engine.dispose()

    assert "SEED_LEAD_PASSWORD" in str(error.value)
    assert PASSWORDS["SEED_LEAD_PASSWORD"] not in str(error.value)
    assert _snapshot(tag)["counts"] == (0, 0, 0), "nothing may be written without every secret"
