"""Helpers for the B05 authentication and authorization tests.

Three ideas keep these tests honest:

* a **controlled clock** replaces the session and throttle clocks, so the 30-minute
  and 8-hour boundaries are exercised without waiting;
* every fixture row is created with a unique suffix and removed afterwards, so a
  run leaves the database exactly as it found it (the app role cannot delete, so
  setup and teardown use the owner identity);
* the test client speaks HTTPS, because a `Secure` cookie is the requirement and
  the tests must not weaken it.
"""

from __future__ import annotations

import os
import uuid
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from typing import Annotated
from urllib.parse import quote

from fastapi import Depends, FastAPI
from fastapi.testclient import TestClient
from pydantic import BaseModel
from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine

from app.api.errors import EXTRA_CODES, ApiError
from app.auth.dependencies import Actor, require_capability, require_service
from app.auth.passwords import TEST_HASHER, hash_password
from app.auth.policy import Capability, decide_policy_violation
from app.auth.service_auth import ServicePrincipal
from app.auth.sessions import SessionService
from app.auth.throttle import LoginThrottle
from app.auth.tokens import build_service_token, service_secret_hash
from app.config import Settings
from app.main import create_app

#: The origin the test client presents, and the only one the app allows here.
ORIGIN = "https://test.local"
BASE_URL = ORIGIN

#: One password for every sandbox identity; it is a fixture value, not a secret.
TEST_PASSWORD = "sandbox-test-password-1"

TEST_IDLE_MINUTES = 30
TEST_ABSOLUTE_HOURS = 8


class FakeClock:
    """A clock the test drives, in both aware-datetime and monotonic forms."""

    def __init__(self, start: datetime | None = None) -> None:
        self._now = start or datetime(2026, 12, 24, 6, 0, tzinfo=UTC)

    def __call__(self) -> datetime:
        return self._now

    def monotonic(self) -> float:
        return self._now.timestamp()

    def advance(self, **delta: float) -> datetime:
        self._now += timedelta(**delta)
        return self._now

    @property
    def now(self) -> datetime:
        return self._now


@dataclass
class Sandbox:
    """The synthetic identities one test owns."""

    prefix: str
    merchant_id: uuid.UUID
    merchant_ref: str
    other_merchant_id: uuid.UUID
    other_merchant_ref: str
    source_id: uuid.UUID
    courier_id: uuid.UUID
    users: dict[str, uuid.UUID] = field(default_factory=dict)
    credential_id: uuid.UUID | None = None
    service_secret: str = ""
    #: A second credential with a narrower allowlist, for scope-denial tests.
    narrow_credential_id: uuid.UUID | None = None
    narrow_secret: str = ""

    def username(self, role: str) -> str:
        return f"{self.prefix}-{role}"

    def service_token(self) -> str:
        assert self.credential_id is not None
        return build_service_token(self.credential_id, self.service_secret)

    def narrow_token(self) -> str:
        assert self.narrow_credential_id is not None
        return build_service_token(self.narrow_credential_id, self.narrow_secret)


#: Roles seeded in the sandbox merchant, plus the edge cases the PRD mentions.
ROLE_USERS: dict[str, str | None] = {
    "analyst": "analyst",
    "reviewer": "reviewer",
    "lead": "lead",
    "maintainer": "maintainer",
    "outsider": "analyst",  # same role, different merchant
    "disabled": "analyst",  # user switched off
    "inactive": "analyst",  # membership switched off
    "nomember": None,  # active user with no membership at all
}


def owner_engine(environment: dict[str, str] | None = None) -> Engine:
    """An engine using the owner identity: setup and teardown only."""
    env = dict(os.environ if environment is None else environment)
    password = quote(env["PARCELPROOF_OWNER_PASSWORD"], safe="")
    url = (
        f"postgresql+psycopg://{env.get('PARCELPROOF_OWNER_USER', 'parcelproof_owner')}:{password}"
        f"@{env['POSTGRES_HOST']}:{env['POSTGRES_PORT']}/{env['PARCELPROOF_DB_NAME']}"
    )
    return create_engine(url, isolation_level="READ COMMITTED")


def create_sandbox(engine: Engine, *, password: str = TEST_PASSWORD) -> Sandbox:
    """Insert one merchant, another merchant, and the identities B05 must handle."""
    prefix = f"t{uuid.uuid4().hex[:8]}"
    sandbox = Sandbox(
        prefix=prefix,
        merchant_id=uuid.uuid4(),
        merchant_ref=f"M-{prefix.upper()}",
        other_merchant_id=uuid.uuid4(),
        other_merchant_ref=f"M-{prefix.upper()}-B",
        source_id=uuid.uuid4(),
        courier_id=uuid.uuid4(),
        service_secret=f"service-{uuid.uuid4().hex}",
        credential_id=uuid.uuid4(),
        narrow_credential_id=uuid.uuid4(),
        narrow_secret=f"narrow-{uuid.uuid4().hex}",
    )
    stored = hash_password(password, hasher=TEST_HASHER)

    with engine.begin() as conn:
        for merchant_id, ref in (
            (sandbox.merchant_id, sandbox.merchant_ref),
            (sandbox.other_merchant_id, sandbox.other_merchant_ref),
        ):
            conn.execute(
                text("INSERT INTO app.merchants (id, merchant_ref, display_name) VALUES (:id, :ref, :name)"),
                {"id": merchant_id, "ref": ref, "name": f"Sandbox {ref}"},
            )

        conn.execute(
            text("INSERT INTO app.couriers (id, courier_ref, display_name) VALUES (:id, :ref, :name)"),
            {"id": sandbox.courier_id, "ref": f"CR-{prefix.upper()}", "name": "Sandbox Courier"},
        )
        conn.execute(
            text("INSERT INTO app.sources (id, merchant_id, kind, name) VALUES (:id, :merchant, 'message', :name)"),
            {"id": sandbox.source_id, "merchant": sandbox.merchant_id, "name": f"Source {prefix}"},
        )

        for role, desk_role in ROLE_USERS.items():
            user_id = uuid.uuid4()
            sandbox.users[role] = user_id
            username = sandbox.username(role)
            conn.execute(
                text(
                    "INSERT INTO app.users (id, username, display_name, password_hash, is_active) "
                    "VALUES (:id, :username, :name, :hash, :active)"
                ),
                {
                    "id": user_id,
                    "username": username,
                    "name": f"Sandbox {role.title()}",
                    "hash": stored,
                    "active": role != "disabled",
                },
            )
            if desk_role is None:
                continue
            merchant_id = sandbox.other_merchant_id if role == "outsider" else sandbox.merchant_id
            conn.execute(
                text(
                    "INSERT INTO app.memberships (id, merchant_id, user_id, role, is_active) "
                    "VALUES (:id, :merchant, :user, :role, :active)"
                ),
                {
                    "id": uuid.uuid4(),
                    "merchant": merchant_id,
                    "user": user_id,
                    "role": desk_role,
                    "active": role != "inactive",
                },
            )

        conn.execute(
            text(
                "INSERT INTO app.source_credentials "
                "(id, merchant_id, source_id, courier_id, kind, label, secret_hash, allowed_operations) "
                "VALUES (:id, :merchant, :source, NULL, 'automation', :label, :hash, :operations)"
            ),
            {
                "id": sandbox.credential_id,
                "merchant": sandbox.merchant_id,
                "source": sandbox.source_id,
                "label": f"automation-{prefix}",
                "hash": service_secret_hash(sandbox.service_secret),
                "operations": ["jobs.claim", "service.introspect"],
            },
        )
        conn.execute(
            text(
                "INSERT INTO app.source_credentials "
                "(id, merchant_id, source_id, courier_id, kind, label, secret_hash, allowed_operations) "
                "VALUES (:id, :merchant, :source, NULL, 'automation', :label, :hash, :operations)"
            ),
            {
                "id": sandbox.narrow_credential_id,
                "merchant": sandbox.merchant_id,
                "source": sandbox.source_id,
                "label": f"narrow-{prefix}",
                "hash": service_secret_hash(sandbox.narrow_secret),
                "operations": ["service.introspect"],
            },
        )
    return sandbox


def destroy_sandbox(engine: Engine, sandbox: Sandbox) -> None:
    """Remove every row the fixture created, children first."""
    user_ids = list(sandbox.users.values())
    with engine.begin() as conn:
        conn.execute(
            text("DELETE FROM app.sessions WHERE user_id = ANY(:user_ids)"),
            {"user_ids": user_ids},
        )
        conn.execute(
            text("DELETE FROM app.memberships WHERE user_id = ANY(:user_ids)"),
            {"user_ids": user_ids},
        )
        conn.execute(
            text("DELETE FROM app.source_credentials WHERE id = :id"),
            {"id": sandbox.credential_id},
        )
        conn.execute(
            text("DELETE FROM app.source_credentials WHERE id = :id"),
            {"id": sandbox.narrow_credential_id},
        )
        conn.execute(text("DELETE FROM app.sources WHERE id = :id"), {"id": sandbox.source_id})
        conn.execute(text("DELETE FROM app.couriers WHERE id = :id"), {"id": sandbox.courier_id})
        conn.execute(text("DELETE FROM app.users WHERE id = ANY(:user_ids)"), {"user_ids": user_ids})
        conn.execute(
            text("DELETE FROM app.merchants WHERE id = ANY(:ids)"),
            {"ids": [sandbox.merchant_id, sandbox.other_merchant_id]},
        )


def auth_settings(base: Settings) -> Settings:
    """Live settings, with the origin and limits the tests depend on pinned."""
    return base.model_copy(
        update={
            "allowed_origins": (ORIGIN,),
            "session_idle_minutes": TEST_IDLE_MINUTES,
            "session_absolute_hours": TEST_ABSOLUTE_HOURS,
            "login_max_failures": 5,
            "login_window_seconds": 300,
            "login_lockout_seconds": 60,
        }
    )


def make_auth_app(settings: Settings, clock: FakeClock) -> FastAPI:
    """An application whose session and throttle clocks the test controls."""
    application = create_app(settings)
    application.state.session_service = SessionService(settings, clock=clock)
    application.state.login_throttle = LoginThrottle(
        max_failures=settings.login_max_failures,
        window_seconds=settings.login_window_seconds,
        lockout_seconds=settings.login_lockout_seconds,
        clock=clock.monotonic,
    )
    add_auth_probe_routes(application)
    return application


def csrf_headers(client: TestClient, *, origin: str = ORIGIN) -> dict[str, str]:
    """The header pair a browser sends: the readable cookie echoed, plus origin."""
    token = client.cookies.get("pp_csrf")
    assert token, "call /v1/auth/csrf first"
    return {"Origin": origin, "X-CSRF-Token": token}


def fetch_csrf(client: TestClient) -> str:
    response = client.get("/v1/auth/csrf", headers={"Origin": ORIGIN})
    assert response.status_code == 200, response.text
    return response.json()["csrf_token"]


def login(client: TestClient, username: str, password: str = TEST_PASSWORD):
    """Sign in, assuming a CSRF cookie is already present."""
    return client.post(
        "/v1/auth/login",
        json={"username": username, "password": password},
        headers=csrf_headers(client),
    )


def sign_in(client: TestClient, username: str, password: str = TEST_PASSWORD):
    """Fetch a CSRF token then sign in. Returns the login response."""
    fetch_csrf(client)
    return login(client, username, password)


class DecisionProbe(BaseModel):
    """Body for the self-approval probe."""

    author_user_id: uuid.UUID


class ScopeProbe(BaseModel):
    """Body carrying a merchant the client would like to act as."""

    merchant_ref: str


def add_auth_probe_routes(application: FastAPI) -> None:
    """Attach authorization probes for capabilities whose routes arrive later.

    B05 must prove the matrix without inventing business endpoints, so these exist
    only inside the test application and never in the OpenAPI document.
    """

    def identity_probe(
        actor: Annotated[Actor, Depends(require_capability(Capability.EVIDENCE_READ))],
    ) -> dict[str, str]:
        return {"username": actor.username, "role": actor.role, "merchant_ref": actor.merchant_ref}

    def submit_probe(actor: Annotated[Actor, Depends(require_capability(Capability.DRAFT_SUBMIT))]) -> dict[str, str]:
        return {"username": actor.username, "submitted_by": str(actor.user_id)}

    def decide_probe(
        payload: DecisionProbe,
        actor: Annotated[Actor, Depends(require_capability(Capability.DRAFT_DECIDE))],
    ) -> dict[str, str]:
        violation = decide_policy_violation(actor.user_id, payload.author_user_id)
        if violation is not None:
            entry = EXTRA_CODES[violation]
            raise ApiError(entry.status, code=entry.spec.code, message=entry.spec.message)
        return {"decision": "accepted", "decided_by": str(actor.user_id)}

    def export_probe(actor: Annotated[Actor, Depends(require_capability(Capability.HISTORY_EXPORT))]) -> dict[str, str]:
        return {"exported_by": str(actor.user_id)}

    def replay_probe(actor: Annotated[Actor, Depends(require_capability(Capability.JOB_REPLAY))]) -> dict[str, str]:
        return {"replayed_by": str(actor.user_id)}

    def health_probe(actor: Annotated[Actor, Depends(require_capability(Capability.HEALTH_READ))]) -> dict[str, str]:
        return {"role": actor.role}

    def scope_probe(
        payload: ScopeProbe,
        actor: Annotated[Actor, Depends(require_capability(Capability.EVIDENCE_READ))],
    ) -> dict[str, str]:
        """The body's merchant is ignored: scope comes from the session only."""
        return {"merchant_ref": actor.merchant_ref, "ignored_body_merchant_ref": payload.merchant_ref}

    def claim_probe(
        principal: Annotated[ServicePrincipal, Depends(require_service("jobs.claim"))],
    ) -> dict[str, str]:
        return {"label": principal.label, "kind": principal.kind}

    application.add_api_route("/v1/_probe/evidence", identity_probe, methods=["GET"], include_in_schema=False)
    application.add_api_route("/v1/_probe/submit", submit_probe, methods=["POST"], include_in_schema=False)
    application.add_api_route("/v1/_probe/decide", decide_probe, methods=["POST"], include_in_schema=False)
    application.add_api_route("/v1/_probe/export", export_probe, methods=["GET"], include_in_schema=False)
    application.add_api_route("/v1/_probe/replay", replay_probe, methods=["POST"], include_in_schema=False)
    application.add_api_route("/v1/_probe/health", health_probe, methods=["GET"], include_in_schema=False)
    application.add_api_route("/v1/_probe/scope", scope_probe, methods=["POST"], include_in_schema=False)
    application.add_api_route("/internal/_probe/claim", claim_probe, methods=["POST"], include_in_schema=False)


@contextmanager
def sandbox_client(settings: Settings, clock: FakeClock) -> Iterator[TestClient]:
    """A client over HTTPS (so `Secure` cookies work) that never raises on 500."""
    with TestClient(make_auth_app(settings, clock), base_url=BASE_URL, raise_server_exceptions=False) as client:
        yield client
