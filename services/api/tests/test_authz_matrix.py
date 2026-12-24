"""The PRD capability matrix, enforced (B05, STEP 4).

Scenarios 15, 16 and 17. The policy is checked row by row against PRD section 4,
and then the same rows are exercised through real routes: a capability probe per
capability, so the dependency — not the test's opinion — decides.

The probes live only in the test application (see `auth_support`), because B09+
own the business endpoints these capabilities will protect.
"""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from app.auth.policy import ROLE_CAPABILITIES, Capability, Role, capabilities_for, may
from tests.auth_support import csrf_headers, sign_in

#: PRD section 4, "Who can do what", transcribed independently of the code.
PRD_MATRIX: dict[Capability, set[str]] = {
    Capability.EVIDENCE_READ: {"analyst", "reviewer", "lead"},
    Capability.EVIDENCE_WRITE: {"analyst", "lead"},
    Capability.DRAFT_SUBMIT: {"analyst", "lead"},
    Capability.DRAFT_DECIDE: {"reviewer"},
    Capability.HISTORY_EXPORT: {"reviewer", "lead"},
    Capability.JOB_INSPECT: {"lead", "maintainer"},
    Capability.JOB_REPLAY: {"lead", "maintainer"},
    Capability.HEALTH_READ: {"analyst", "reviewer", "lead", "maintainer"},
}

#: (method, path, capability) — every probe a future batch will replace.
PROBES: list[tuple[str, str, Capability]] = [
    ("GET", "/v1/_probe/evidence", Capability.EVIDENCE_READ),
    ("GET", "/v1/_probe/export", Capability.HISTORY_EXPORT),
    ("GET", "/v1/_probe/health", Capability.HEALTH_READ),
    ("POST", "/v1/_probe/submit", Capability.DRAFT_SUBMIT),
    ("POST", "/v1/_probe/replay", Capability.JOB_REPLAY),
]


def _call(client: TestClient, method: str, path: str):
    if method == "GET":
        return client.get(path)
    return client.post(path, json={}, headers=csrf_headers(client))


@pytest.mark.parametrize("capability", sorted(PRD_MATRIX, key=str))
def test_the_matrix_matches_the_prd_row_by_row(capability: Capability) -> None:
    allowed = PRD_MATRIX[capability]
    for role in Role:
        assert may(role, capability) is (role.value in allowed), f"{role} / {capability}"


def test_every_declared_capability_is_covered_by_the_prd_table() -> None:
    declared = {capability for capabilities in ROLE_CAPABILITIES.values() for capability in capabilities}
    assert declared == set(PRD_MATRIX), "a capability exists that the PRD does not describe"


def test_an_unknown_role_gets_nothing() -> None:
    assert capabilities_for("superuser") == frozenset()
    assert may("superuser", Capability.EVIDENCE_READ) is False
    assert may("", Capability.HEALTH_READ) is False


def test_a_maintainer_sees_health_metadata_only() -> None:
    assert capabilities_for("maintainer") == {
        Capability.JOB_INSPECT,
        Capability.JOB_REPLAY,
        Capability.HEALTH_READ,
    }


def test_a_lead_may_not_approve_a_draft() -> None:
    """PRD section 4: only a reviewer decides, even though a lead does more besides."""
    assert may("lead", Capability.DRAFT_SUBMIT) is True
    assert may("lead", Capability.DRAFT_DECIDE) is False
    assert may("reviewer", Capability.DRAFT_SUBMIT) is False


@pytest.mark.parametrize("role", [role.value for role in Role])
@pytest.mark.parametrize(("method", "path", "capability"), PROBES)
def test_15_a_route_allows_exactly_the_roles_the_prd_allows(
    new_client, auth_env, role, method, path, capability
) -> None:
    client: TestClient = new_client()
    assert sign_in(client, auth_env.sandbox.username(role)).status_code == 200

    response = _call(client, method, path)

    if may(role, capability):
        assert response.status_code == 200, f"{role} should reach {path}: {response.text}"
    else:
        assert response.status_code == 403, f"{role} must not reach {path}"
        assert response.json()["code"] == "FORBIDDEN"


def test_15_an_analyst_may_not_decide(new_client, auth_env) -> None:
    client: TestClient = new_client()
    sign_in(client, auth_env.sandbox.username("analyst"))
    response = client.post(
        "/v1/_probe/decide",
        json={"author_user_id": str(auth_env.sandbox.users["reviewer"])},
        headers=csrf_headers(client),
    )
    assert response.status_code == 403
    assert response.json()["code"] == "FORBIDDEN"


def test_15_a_maintainer_may_not_read_evidence(new_client, auth_env) -> None:
    client: TestClient = new_client()
    sign_in(client, auth_env.sandbox.username("maintainer"))
    response = client.get("/v1/_probe/evidence")
    assert response.status_code == 403
    assert response.json()["code"] == "FORBIDDEN"


def test_16_merchant_scope_comes_from_the_session_not_the_body(new_client, auth_env) -> None:
    """A user of merchant B cannot act as merchant A by asking politely."""
    client: TestClient = new_client()
    assert sign_in(client, auth_env.sandbox.username("outsider")).status_code == 200

    response = client.post(
        "/v1/_probe/scope",
        json={"merchant_ref": auth_env.sandbox.merchant_ref},
        headers=csrf_headers(client),
    )

    assert response.status_code == 200
    body = response.json()
    assert body["merchant_ref"] == auth_env.sandbox.other_merchant_ref, "the session's merchant wins"
    assert body["ignored_body_merchant_ref"] == auth_env.sandbox.merchant_ref, "the body is recorded but unused"


def test_16_two_members_of_different_merchants_never_share_a_scope(new_client, auth_env) -> None:
    inside: TestClient = new_client()
    outside: TestClient = new_client()
    sign_in(inside, auth_env.sandbox.username("analyst"))
    sign_in(outside, auth_env.sandbox.username("outsider"))

    merchant_a = inside.get("/v1/_probe/evidence").json()["merchant_ref"]
    merchant_b = outside.get("/v1/_probe/evidence").json()["merchant_ref"]

    assert merchant_a == auth_env.sandbox.merchant_ref
    assert merchant_b == auth_env.sandbox.other_merchant_ref
    assert merchant_a != merchant_b


def test_17_a_reviewer_cannot_decide_their_own_draft(new_client, auth_env) -> None:
    client: TestClient = new_client()
    sign_in(client, auth_env.sandbox.username("reviewer"))

    response = client.post(
        "/v1/_probe/decide",
        json={"author_user_id": str(auth_env.sandbox.users["reviewer"])},
        headers=csrf_headers(client),
    )

    assert response.status_code == 403
    assert response.json()["code"] == "SELF_APPROVAL_FORBIDDEN"


def test_17_a_reviewer_may_decide_someone_elses_draft(new_client, auth_env) -> None:
    client: TestClient = new_client()
    sign_in(client, auth_env.sandbox.username("reviewer"))

    response = client.post(
        "/v1/_probe/decide",
        json={"author_user_id": str(auth_env.sandbox.users["analyst"])},
        headers=csrf_headers(client),
    )

    assert response.status_code == 200
    assert response.json()["decision"] == "accepted"
    assert response.json()["decided_by"] == str(auth_env.sandbox.users["reviewer"])
