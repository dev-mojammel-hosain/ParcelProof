"""Origin and anti-forgery protection (B05, STEP 5, M-13).

Scenarios 11, 12 and 13, plus the CORS stance: the desk is same-origin with the
gateway, so the API never emits a cross-origin allow header.
"""

from __future__ import annotations

from fastapi.testclient import TestClient

from tests.auth_support import ORIGIN, TEST_PASSWORD, fetch_csrf, sign_in


def test_11_a_missing_token_is_refused(new_client, auth_env) -> None:
    client: TestClient = new_client()
    client.get("/v1/auth/csrf", headers={"Origin": ORIGIN})

    response = client.post(
        "/v1/auth/login",
        json={"username": auth_env.sandbox.username("analyst"), "password": TEST_PASSWORD},
        headers={"Origin": ORIGIN},  # cookie present, header absent
    )

    assert response.status_code == 403
    assert response.json()["code"] == "CSRF_TOKEN_INVALID"


def test_11_a_missing_cookie_is_refused(new_client, auth_env) -> None:
    client: TestClient = new_client()
    response = client.post(
        "/v1/auth/login",
        json={"username": auth_env.sandbox.username("analyst"), "password": TEST_PASSWORD},
        headers={"Origin": ORIGIN, "X-CSRF-Token": "invented-token"},
    )

    assert response.status_code == 403
    assert response.json()["code"] == "CSRF_TOKEN_INVALID"


def test_12_a_token_that_does_not_match_the_cookie_is_refused(new_client, auth_env) -> None:
    client: TestClient = new_client()
    fetch_csrf(client)

    response = client.post(
        "/v1/auth/login",
        json={"username": auth_env.sandbox.username("analyst"), "password": TEST_PASSWORD},
        headers={"Origin": ORIGIN, "X-CSRF-Token": "not-the-cookie-value"},
    )

    assert response.status_code == 403
    assert response.json()["code"] == "CSRF_TOKEN_INVALID"


def test_12_a_token_from_another_session_is_refused(new_client, auth_env) -> None:
    """With a session present the token must be the one derived from it."""
    owner: TestClient = new_client()
    sign_in(owner, auth_env.sandbox.username("analyst"))

    intruder: TestClient = new_client()
    fetch_csrf(intruder)
    stolen = intruder.cookies.get("pp_csrf")

    # Send the intruder's cookie/header pair alongside the victim's session.
    intruder.cookies.set("pp_session", owner.cookies.get("pp_session"))
    response = intruder.post("/v1/auth/logout", headers={"Origin": ORIGIN, "X-CSRF-Token": stolen})

    assert response.status_code == 403
    assert response.json()["code"] == "CSRF_TOKEN_INVALID"


def test_13_a_foreign_origin_is_refused(new_client, auth_env) -> None:
    client: TestClient = new_client()
    fetch_csrf(client)
    response = client.post(
        "/v1/auth/login",
        json={"username": auth_env.sandbox.username("analyst"), "password": TEST_PASSWORD},
        headers={"Origin": "https://evil.example", "X-CSRF-Token": client.cookies.get("pp_csrf")},
    )

    assert response.status_code == 403
    assert response.json()["code"] == "ORIGIN_NOT_ALLOWED"


def test_13_a_missing_origin_is_refused_for_mutations(new_client, auth_env) -> None:
    client: TestClient = new_client()
    fetch_csrf(client)
    response = client.post(
        "/v1/auth/login",
        json={"username": auth_env.sandbox.username("analyst"), "password": TEST_PASSWORD},
        headers={"X-CSRF-Token": client.cookies.get("pp_csrf")},
    )

    assert response.status_code == 403
    assert response.json()["code"] == "ORIGIN_NOT_ALLOWED"


def test_safe_methods_do_not_need_a_token(new_client, auth_env) -> None:
    client: TestClient = new_client()
    sign_in(client, auth_env.sandbox.username("reviewer"))

    assert client.get("/v1/auth/me").status_code == 200


def test_csrf_endpoint_is_reachable_without_a_session(client) -> None:
    response = client.get("/v1/auth/csrf")
    assert response.status_code == 200
    assert response.json()["csrf_token"]


def test_no_cross_origin_allow_header_is_ever_sent(client) -> None:
    response = client.get("/v1/auth/csrf", headers={"Origin": "https://elsewhere.example"})
    assert "access-control-allow-origin" not in {name.lower() for name in response.headers}
    assert response.headers.get("access-control-allow-credentials") is None
