"""Seed the sandbox identities (B05, STEP 7).

Creates the minimum needed to exercise authentication and authorization: one
merchant, four people with one role each, a message source with its courier, and
one automation credential. Business fixtures belong to B08 and are not created
here.

Passwords come from the git-ignored `.env`; this tool never prints, logs or stores
one in clear. Every row has a deterministic identifier derived from its name, so
re-running the seed is idempotent, and an unchanged password is left exactly as it
is — which makes the command safe to run on every start.

Refuses to run outside `sandbox` or `test` (S-12).
"""

from __future__ import annotations

import argparse
import os
import sys
import uuid
from collections.abc import Mapping
from dataclasses import dataclass

from sqlalchemy.orm import Session as OrmSession

from app.auth.passwords import hash_password, verify_password
from app.auth.tokens import service_secret_hash
from app.config import ConfigError, Settings
from app.db.engine import Database
from app.db.models.identity import Membership, Merchant, User
from app.db.models.sources import Courier, Source, SourceCredential

#: Fixed namespace: the same name always produces the same identifier.
NAMESPACE = uuid.UUID("8f2f3b6e-1c4a-4f6a-9a58-2b1d4c7e9f01")

ALLOWED_ENVIRONMENTS = frozenset({"sandbox", "test"})

MERCHANT_REF = "M-DESK"
MERCHANT_NAME = "Sandbox Dispatch Desk"
COURIER_REF = "CR-SANDBOX"
COURIER_NAME = "Sandbox Courier"
SOURCE_KIND = "message"
SOURCE_NAME = "Sandbox message export"
CREDENTIAL_LABEL = "n8n-workflow"
CREDENTIAL_OPERATIONS = (
    "jobs.claim",
    "jobs.fail",
    "jobs.renew",
    "messages.predict",
    "messages.resolve",
    "messages.route",
    "service.introspect",
)


@dataclass(frozen=True)
class Identity:
    username: str
    display_name: str
    role: str
    password_key: str


#: One person per role, because the PRD matrix is only meaningful with distinct
#: people: an analyst may not decide, a reviewer may not author.
IDENTITIES: tuple[Identity, ...] = (
    Identity("analyst", "Sandbox Analyst", "analyst", "SEED_ANALYST_PASSWORD"),
    Identity("reviewer", "Sandbox Reviewer", "reviewer", "SEED_REVIEWER_PASSWORD"),
    Identity("lead", "Sandbox Lead", "lead", "SEED_LEAD_PASSWORD"),
    Identity("maintainer", "Sandbox Maintainer", "maintainer", "SEED_MAINTAINER_PASSWORD"),
)

USAGE = """Usage: python -m app.tools.seed [--check]

  --check   report what is present or missing; write nothing
  -h        show this message

Reads SEED_*_PASSWORD and SEED_SERVICE_SECRET from the environment. Values are
never printed. Only PARCELPROOF_ENV=sandbox or test is accepted."""


def stable_id(kind: str, value: str) -> uuid.UUID:
    """A deterministic identifier, so seeding twice cannot create a duplicate."""
    return uuid.uuid5(NAMESPACE, f"{kind}:{value}")


def _upsert(db: OrmSession, model, identifier: uuid.UUID, **values):
    """Create or reconcile one row. Returns (row, changed)."""
    row = db.get(model, identifier)
    if row is None:
        row = model(id=identifier, **values)
        db.add(row)
        return row, True
    changed = False
    for key, value in values.items():
        if getattr(row, key) != value:
            setattr(row, key, value)
            changed = True
    return row, changed


def require_secrets(env: Mapping[str, str]) -> dict[str, str]:
    """Collect the passwords and the service secret, naming any that are missing."""
    wanted = [identity.password_key for identity in IDENTITIES] + ["SEED_SERVICE_SECRET"]
    missing = [key for key in wanted if not (env.get(key) or "").strip()]
    if missing:
        raise ConfigError(f"missing seed secrets: {', '.join(missing)} (run `npm run init-env`)")
    return {key: env[key].strip() for key in wanted}


def seed(db: OrmSession, env: Mapping[str, str], *, apply: bool = True) -> list[str]:
    """Create or reconcile the sandbox identities. Returns report lines."""
    secrets = require_secrets(env)
    report: list[str] = []

    merchant_id = stable_id("merchant", MERCHANT_REF)
    _upsert(
        db,
        Merchant,
        merchant_id,
        merchant_ref=MERCHANT_REF,
        display_name=MERCHANT_NAME,
        currency="BDT",
        environment="sandbox",
    )
    report.append(f"merchant {MERCHANT_REF}")

    courier_id = stable_id("courier", COURIER_REF)
    _upsert(db, Courier, courier_id, courier_ref=COURIER_REF, display_name=COURIER_NAME)
    report.append(f"courier {COURIER_REF}")

    source_id = stable_id("source", SOURCE_NAME)
    _upsert(db, Source, source_id, merchant_id=merchant_id, kind=SOURCE_KIND, name=SOURCE_NAME, is_active=True)

    for identity in IDENTITIES:
        user_id = stable_id("user", identity.username)
        password = secrets[identity.password_key]
        user = db.get(User, user_id)
        if user is None:
            user = User(
                id=user_id,
                username=identity.username,
                display_name=identity.display_name,
                is_active=True,
                password_hash=hash_password(password),
            )
            db.add(user)
        else:
            user.display_name = identity.display_name
            user.is_active = True
            # Hash only when the stored one does not already match, so a repeat run
            # leaves the row untouched instead of writing a fresh salt each time.
            if not verify_password(user.password_hash, password):
                user.password_hash = hash_password(password)

        _upsert(
            db,
            Membership,
            stable_id("membership", f"{MERCHANT_REF}:{identity.username}"),
            merchant_id=merchant_id,
            user_id=user_id,
            role=identity.role,
            is_active=True,
        )
        report.append(f"user {identity.username} role={identity.role}")

    credential_id = stable_id("credential", CREDENTIAL_LABEL)
    _upsert(
        db,
        SourceCredential,
        credential_id,
        merchant_id=merchant_id,
        source_id=source_id,
        courier_id=None,
        kind="automation",
        label=CREDENTIAL_LABEL,
        secret_hash=service_secret_hash(secrets["SEED_SERVICE_SECRET"]),
        allowed_operations=list(CREDENTIAL_OPERATIONS),
        revoked_at=None,
    )
    report.append(f"service credential {CREDENTIAL_LABEL}")

    if apply:
        db.flush()
    else:
        db.rollback()
    return report


def report_missing(db: OrmSession, env: Mapping[str, str]) -> list[str]:
    """Read-only inspection: which identities exist and whether they still match."""
    lines: list[str] = []
    for identity in IDENTITIES:
        user = db.get(User, stable_id("user", identity.username))
        if user is None:
            lines.append(f"missing user {identity.username}")
            continue
        membership = db.get(Membership, stable_id("membership", f"{MERCHANT_REF}:{identity.username}"))
        state = "active" if membership is not None and membership.is_active else "inactive"
        password = (env.get(identity.password_key) or "").strip()
        matches = bool(password) and verify_password(user.password_hash, password)
        lines.append(
            f"user {identity.username} role={identity.role} membership={state} "
            f"password_matches_env={str(matches).lower()}"
        )

    credential = db.get(SourceCredential, stable_id("credential", CREDENTIAL_LABEL))
    if credential is None:
        lines.append(f"missing service credential {CREDENTIAL_LABEL}")
    else:
        lines.append(
            f"service credential {CREDENTIAL_LABEL} revoked={str(credential.revoked_at is not None).lower()} "
            f"operations={len(credential.allowed_operations)}"
        )
    return lines


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(add_help=True, usage=USAGE)
    parser.add_argument("--check", action="store_true", help="report only, write nothing")
    args = parser.parse_args(argv)

    try:
        settings = Settings.from_env(os.environ)
    except ConfigError as error:
        sys.stderr.write(f"configuration error: {error}\n")
        return 2

    if settings.environment not in ALLOWED_ENVIRONMENTS:
        sys.stderr.write(f"seed refuses PARCELPROOF_ENV={settings.environment}; only sandbox or test\n")
        return 2

    database = Database(settings)
    try:
        with database.engine.connect() as connection, OrmSession(bind=connection) as db:
            if args.check:
                for line in report_missing(db, os.environ):
                    sys.stdout.write(f"{line}\n")
            else:
                for line in seed(db, os.environ):
                    sys.stdout.write(f"{line}\n")
                connection.commit()
    except ConfigError as error:
        sys.stderr.write(f"configuration error: {error}\n")
        return 2
    finally:
        database.dispose()

    if not args.check:
        sys.stdout.write("sandbox identities only; passwords live in .env and are never printed\n")
    return 0


if __name__ == "__main__":  # pragma: no cover - module entry point
    raise SystemExit(main())
