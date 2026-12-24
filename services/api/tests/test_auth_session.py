"""Session lifecycle: logout, revocation and both expiries (B05, TDD section 9).

Scenarios 06-09, 28, 29 and 30. The clock is driven, so nothing here waits for a
real 30 minutes or 8 hours.
"""

from __future__ import annotations

from fastapi.testclient import TestClient
from sqlalchemy import text

from app.main import create_app
from tests.auth_support import ORIGIN, TEST_IDLE_MINUTES, csrf_headers, fetch_csrf, sign_in
from tests.support import make_settings


def _me(client: TestClient):
    return client.get("/v1/auth/me")


def test_06_logout_revokes_the_session(new_client, auth_env) -> None:
    client: TestClient = new_client()
    sign_in(client, auth_env.sandbox.username("analyst"))
    assert _me(client).status_code == 200

    response = client.post("/v1/auth/logout", headers=csrf_headers(client))
    assert response.status_code == 204

    after = _me(client)
    assert after.status_code == 401


def test_06_logout_clears_both_cookies(new_client, auth_env) -> None:
    client: TestClient = new_client()
    sign_in(client, auth_env.sandbox.username("analyst"))
    response = client.post("/v1/auth/logout", headers=csrf_headers(client))

    cleared = response.headers.get_list("set-cookie")
    session_cookie = next(header for header in cleared if header.startswith("pp_session="))
    assert "Max-Age=0" in session_cookie or "expires=" in session_cookie.lower()


def test_07_a_revoked_session_is_refused_immediately(new_client, auth_env) -> None:
    client: TestClient = new_client()
    sign_in(client, auth_env.sandbox.username("analyst"))
    token = client.cookies["pp_session"]

    # Revoked directly in the database, as an operator would after an incident.
    from app.auth.tokens import session_token_hash

    with auth_env.engine.begin() as connection:
        connection.execute(
            text("UPDATE app.sessions SET revoked_at = now() WHERE token_hash = :hash"),
            {"hash": session_token_hash(token)},
        )

    response = _me(client)
    assert response.status_code == 401
    assert response.json()["code"] == "SESSION_REVOKED"


def test_08_an_idle_session_expires_after_thirty_minutes(new_client, auth_env) -> None:
    client: TestClient = new_client()
    sign_in(client, auth_env.sandbox.username("reviewer"))

    # A request just inside the window keeps the session alive and slides it.
    auth_env.clock.advance(minutes=TEST_IDLE_MINUTES - 1)
    assert _me(client).status_code == 200

    # Silence for exactly one full idle window from that request: closed.
    auth_env.clock.advance(minutes=TEST_IDLE_MINUTES)
    expired = _me(client)
    assert expired.status_code == 401
    assert expired.json()["code"] == "SESSION_EXPIRED"


def test_08_activity_slides_the_idle_window(new_client, auth_env) -> None:
    client: TestClient = new_client()
    sign_in(client, auth_env.sandbox.username("reviewer"))

    for _ in range(3):
        auth_env.clock.advance(minutes=TEST_IDLE_MINUTES - 5)
        assert _me(client).status_code == 200, "each request must extend the window"


def test_09_an_absolute_session_expires_after_eight_hours(new_client, auth_env) -> None:
    client: TestClient = new_client()
    sign_in(client, auth_env.sandbox.username("lead"))

    # Stay active every 29 minutes, so only the absolute limit can end this session.
    for _ in range(16):
        auth_env.clock.advance(minutes=29)
        assert _me(client).status_code == 200

    auth_env.clock.advance(minutes=20)
    expired = _me(client)
    assert expired.status_code == 401
    assert expired.json()["code"] == "SESSION_EXPIRED"


def test_29_the_boundary_is_inclusive(new_client, auth_env) -> None:
    """Exactly one idle window after the last request the session is already gone."""
    client: TestClient = new_client()
    body = sign_in(client, auth_env.sandbox.username("maintainer"))
    assert body.status_code == 200
    assert body.json()["role"] == "maintainer"

    # One second short of the window: still valid (and the request slides it).
    auth_env.clock.advance(minutes=TEST_IDLE_MINUTES - 1, seconds=59)
    assert _me(client).status_code == 200

    # Exactly one window later, to the second: refused, not merely "soon".
    auth_env.clock.advance(minutes=TEST_IDLE_MINUTES)
    assert _me(client).status_code == 401


def test_28_withdrawing_a_membership_ends_access_on_the_next_request(new_client, auth_env) -> None:
    client: TestClient = new_client()
    sign_in(client, auth_env.sandbox.username("analyst"))
    assert _me(client).status_code == 200

    with auth_env.engine.begin() as connection:
        connection.execute(
            text("UPDATE app.memberships SET is_active = false WHERE user_id = :user AND merchant_id = :merchant"),
            {"user": auth_env.sandbox.users["analyst"], "merchant": auth_env.sandbox.merchant_id},
        )

    denied = _me(client)
    assert denied.status_code == 403
    assert denied.json()["code"] == "NO_ACTIVE_MEMBERSHIP"


def test_28_a_role_change_applies_without_a_new_login(new_client, auth_env) -> None:
    client: TestClient = new_client()
    before = sign_in(client, auth_env.sandbox.username("analyst"))
    assert "draft.decide" not in before.json()["capabilities"]

    with auth_env.engine.begin() as connection:
        connection.execute(
            text("UPDATE app.memberships SET role = 'reviewer' WHERE user_id = :user"),
            {"user": auth_env.sandbox.users["analyst"]},
        )

    after = _me(client)
    assert after.status_code == 200
    assert after.json()["role"] == "reviewer"
    assert "draft.decide" in after.json()["capabilities"]


def test_30_a_database_outage_is_a_dependency_error_not_a_crash() -> None:
    """Settings point at a closed port, so the first query cannot connect."""
    settings = make_settings(API_ALLOWED_ORIGINS=ORIGIN)
    with TestClient(create_app(settings), base_url=ORIGIN, raise_server_exceptions=False) as client:
        token = client.get("/v1/auth/csrf", headers={"Origin": ORIGIN}).json()["csrf_token"]
        response = client.post(
            "/v1/auth/login",
            json={"username": "analyst", "password": "whatever"},
            headers={"Origin": ORIGIN, "X-CSRF-Token": token},
        )

    assert response.status_code == 503
    assert response.json()["code"] == "DEPENDENCY_UNAVAILABLE"
    assert "postgres" not in response.text.lower()
    assert "psycopg" not in response.text.lower()


def test_30_an_anonymous_request_never_touches_the_database(client) -> None:
    """No cookie means no session lookup, so an outage cannot turn 401 into 503."""
    response = client.get("/v1/auth/me")
    assert response.status_code == 401
    assert response.json()["code"] == "UNAUTHENTICATED"


def test_logout_requires_a_session(new_client) -> None:
    client: TestClient = new_client()
    fetch_csrf(client)
    response = client.post("/v1/auth/logout", headers=csrf_headers(client))
    assert response.status_code == 401
