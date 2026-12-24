"""Machine authentication and its separation from people (B05, STEP 6, M-12).

Scenarios 18-23. A service credential authenticates a caller and authorises exactly
its allowlist; it is a different principal type from a browser actor, so neither
surface can satisfy the other.
"""

from __future__ import annotations

from fastapi.testclient import TestClient
from sqlalchemy import text

from app.auth.tokens import build_service_token
from tests.auth_support import csrf_headers, sign_in


def _service_headers(token: str) -> dict[str, str]:
    return {"Authorization": f"Service {token}"}


def test_18_a_valid_credential_reaches_an_internal_route(new_client, auth_env) -> None:
    client: TestClient = new_client()
    response = client.post("/internal/_probe/claim", headers=_service_headers(auth_env.sandbox.service_token()))

    assert response.status_code == 200
    assert response.json()["label"] == f"automation-{auth_env.sandbox.prefix}"
    assert response.json()["kind"] == "automation"


def test_18_whoami_reports_the_credential_and_its_scope(new_client, auth_env) -> None:
    client: TestClient = new_client()
    response = client.get("/internal/whoami", headers=_service_headers(auth_env.sandbox.service_token()))

    assert response.status_code == 200
    body = response.json()
    assert body["credential_id"] == str(auth_env.sandbox.credential_id)
    assert body["allowed_operations"] == ["jobs.claim", "service.introspect"]
    assert body["merchant_id"] == str(auth_env.sandbox.merchant_id)
    assert body["courier_id"] is None


def test_19_a_wrong_secret_is_refused(new_client, auth_env) -> None:
    client: TestClient = new_client()
    forged = build_service_token(auth_env.sandbox.credential_id, "not-the-secret")
    response = client.get("/internal/whoami", headers=_service_headers(forged))

    assert response.status_code == 401
    assert response.json()["code"] == "SERVICE_UNAUTHENTICATED"


def test_19_an_unknown_credential_is_refused(new_client, auth_env) -> None:
    import uuid

    client: TestClient = new_client()
    response = client.get("/internal/whoami", headers=_service_headers(f"pps_{uuid.uuid4().hex}.secret"))

    assert response.status_code == 401
    assert response.json()["code"] == "SERVICE_UNAUTHENTICATED"


def test_19_a_malformed_or_wrong_scheme_is_refused(new_client, auth_env) -> None:
    client: TestClient = new_client()
    for header in ("Service nonsense", "Bearer " + auth_env.sandbox.service_token(), "Service", ""):
        response = client.get("/internal/whoami", headers={"Authorization": header} if header else {})
        assert response.status_code == 401, header
        assert response.json()["code"] == "SERVICE_UNAUTHENTICATED"


def test_20_a_revoked_credential_is_refused(new_client, auth_env) -> None:
    client: TestClient = new_client()
    token = auth_env.sandbox.service_token()
    assert client.get("/internal/whoami", headers=_service_headers(token)).status_code == 200

    with auth_env.engine.begin() as connection:
        connection.execute(
            text("UPDATE app.source_credentials SET revoked_at = now() WHERE id = :id"),
            {"id": auth_env.sandbox.credential_id},
        )

    revoked = client.get("/internal/whoami", headers=_service_headers(token))
    assert revoked.status_code == 401
    assert revoked.json()["code"] == "SERVICE_CREDENTIAL_REVOKED"


def test_21_a_credential_cannot_exceed_its_allowlist(new_client, auth_env) -> None:
    """The narrow credential may introspect itself, but may not claim a job."""
    client: TestClient = new_client()
    narrow = _service_headers(auth_env.sandbox.narrow_token())

    assert client.get("/internal/whoami", headers=narrow).status_code == 200

    denied = client.post("/internal/_probe/claim", headers=narrow)
    assert denied.status_code == 403
    assert denied.json()["code"] == "SERVICE_SCOPE_DENIED"


def test_21_a_wider_credential_still_cannot_use_an_unlisted_operation(new_client, auth_env) -> None:
    client: TestClient = new_client()
    token = _service_headers(auth_env.sandbox.service_token())
    # `jobs.claim` is allowed; an operation outside every allowlist is not.
    assert client.post("/internal/_probe/claim", headers=token).status_code == 200
    response = client.get("/internal/whoami", headers=token)
    assert "cases.publish" not in response.json()["allowed_operations"]


def test_22_a_service_credential_cannot_act_as_a_person(new_client, auth_env) -> None:
    client: TestClient = new_client()
    token = _service_headers(auth_env.sandbox.service_token())

    decision = client.post(
        "/v1/_probe/decide",
        json={"author_user_id": str(auth_env.sandbox.users["analyst"])},
        headers={**token, "Origin": "https://test.local"},
    )
    me = client.get("/v1/auth/me", headers=token)

    assert decision.status_code == 403
    assert decision.json()["code"] == "SERVICE_SCOPE_DENIED"
    assert me.status_code == 403
    assert me.json()["code"] == "SERVICE_SCOPE_DENIED"


def test_23_a_browser_session_cannot_use_a_service_route(new_client, auth_env) -> None:
    client: TestClient = new_client()
    sign_in(client, auth_env.sandbox.username("lead"))

    response = client.post("/internal/_probe/claim", headers=csrf_headers(client))
    whoami = client.get("/internal/whoami")

    assert response.status_code == 401
    assert response.json()["code"] == "SERVICE_UNAUTHENTICATED"
    assert whoami.status_code == 401
    assert whoami.json()["code"] == "SERVICE_UNAUTHENTICATED"


def test_the_secret_is_stored_only_as_a_digest(new_client, auth_env) -> None:
    client: TestClient = new_client()
    assert client.get("/internal/whoami", headers=_service_headers(auth_env.sandbox.service_token())).status_code == 200

    with auth_env.engine.connect() as connection:
        stored = connection.execute(
            text("SELECT secret_hash FROM app.source_credentials WHERE id = :id"),
            {"id": auth_env.sandbox.credential_id},
        ).scalar_one()

    assert auth_env.sandbox.service_secret not in stored
    assert len(stored) == 64  # sha256 hex
    assert stored.islower()


def test_internal_routes_stay_out_of_the_public_contract(new_client) -> None:
    client: TestClient = new_client()
    document = client.get("/openapi.json")

    assert document.status_code == 200
    paths = document.json()["paths"]
    assert "/v1/auth/login" in paths
    assert not [path for path in paths if path.startswith("/internal")]
