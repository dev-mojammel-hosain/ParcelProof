"""Login, cookie attributes and failure handling (B05, TDD section 9).

Scenarios 01-05, 10, 24, 25 and 27 of the B05 acceptance list.
"""

from __future__ import annotations

import logging

from fastapi.testclient import TestClient

from tests.auth_support import TEST_PASSWORD, fetch_csrf, login, sign_in


def _set_cookie_headers(response) -> list[str]:
    return response.headers.get_list("set-cookie")


def test_01_login_succeeds_and_returns_the_identity(new_client, auth_env) -> None:
    client: TestClient = new_client()
    response = sign_in(client, auth_env.sandbox.username("analyst"))

    assert response.status_code == 200, response.text
    body = response.json()
    assert body["username"] == auth_env.sandbox.username("analyst")
    assert body["role"] == "analyst"
    assert body["merchant_ref"] == auth_env.sandbox.merchant_ref
    assert "evidence.read" in body["capabilities"]
    assert "draft.decide" not in body["capabilities"]


def test_01_login_sets_a_session_and_a_csrf_cookie(new_client, auth_env) -> None:
    client: TestClient = new_client()
    response = sign_in(client, auth_env.sandbox.username("reviewer"))

    assert response.status_code == 200
    assert client.cookies.get("pp_session")
    assert client.cookies.get("pp_csrf")


def test_27_cookies_are_secure_httponly_and_samesite(new_client, auth_env) -> None:
    client: TestClient = new_client()
    response = sign_in(client, auth_env.sandbox.username("lead"))

    headers = _set_cookie_headers(response)
    session_cookie = next(header for header in headers if header.startswith("pp_session="))
    csrf_cookie = next(header for header in headers if header.startswith("pp_csrf="))

    for attribute in ("Secure", "HttpOnly", "SameSite=lax", "Path=/"):
        assert attribute in session_cookie, session_cookie
    # The CSRF cookie must be readable by the page, so it is not HttpOnly.
    assert "Secure" in csrf_cookie
    assert "HttpOnly" not in csrf_cookie
    assert "SameSite=lax" in csrf_cookie


def test_02_wrong_password_is_refused_generically(new_client, auth_env) -> None:
    client: TestClient = new_client()
    fetch_csrf(client)
    response = login(client, auth_env.sandbox.username("analyst"), "definitely-not-the-password")

    assert response.status_code == 401
    assert response.json()["code"] == "INVALID_CREDENTIALS"


def test_03_unknown_user_is_refused_with_the_same_answer(new_client, auth_env) -> None:
    client: TestClient = new_client()
    fetch_csrf(client)
    unknown = login(client, "nobody-at-all", TEST_PASSWORD)

    assert unknown.status_code == 401
    assert unknown.json()["code"] == "INVALID_CREDENTIALS"
    # Same message as a wrong password: the client cannot tell the cases apart.
    wrong = login(client, auth_env.sandbox.username("analyst"), "also-wrong")
    assert unknown.json()["message"] == wrong.json()["message"]


def test_04_disabled_user_cannot_sign_in(new_client, auth_env) -> None:
    client: TestClient = new_client()
    response = sign_in(client, auth_env.sandbox.username("disabled"))

    assert response.status_code == 401
    assert response.json()["code"] == "INVALID_CREDENTIALS"
    assert client.cookies.get("pp_session") is None


def test_05_inactive_membership_cannot_sign_in(new_client, auth_env) -> None:
    client: TestClient = new_client()
    inactive = sign_in(client, auth_env.sandbox.username("inactive"))
    assert inactive.status_code == 401
    assert inactive.json()["code"] == "INVALID_CREDENTIALS"

    nomember = sign_in(client, auth_env.sandbox.username("nomember"))
    assert nomember.status_code == 401
    assert nomember.json()["code"] == "INVALID_CREDENTIALS"


def test_10_session_rotates_at_login_and_the_old_token_is_dead(new_client, auth_env) -> None:
    client: TestClient = new_client()
    first = sign_in(client, auth_env.sandbox.username("analyst"))
    assert first.status_code == 200
    old_token = first.cookies["pp_session"]

    second = sign_in(client, auth_env.sandbox.username("analyst"))
    assert second.status_code == 200
    new_token = second.cookies["pp_session"]
    assert new_token != old_token

    # A client holding only the replaced token is refused.
    replay: TestClient = new_client()
    replay.cookies.set("pp_session", old_token)
    replayed = replay.get("/v1/auth/me")
    assert replayed.status_code == 401
    assert replayed.json()["code"] == "SESSION_REVOKED"


def test_24_no_secret_reaches_the_response_or_the_log(new_client, auth_env) -> None:
    client: TestClient = new_client()
    fetch_csrf(client)
    wrong = "wrong-password-must-not-appear"

    logger = logging.getLogger("parcelproof.api.auth")
    captured: list[str] = []

    class Capture(logging.Handler):
        def emit(self, record: logging.LogRecord) -> None:
            captured.append(record.getMessage())
            for key, value in record.__dict__.items():
                if not key.startswith("_") and key not in {"msg", "args", "levelname", "levelno", "name"}:
                    captured.append(f"{key}={value}")

    handler = Capture()
    previous_level = logger.level
    logger.addHandler(handler)
    logger.setLevel(logging.DEBUG)
    try:
        response = login(client, auth_env.sandbox.username("analyst"), wrong)
    finally:
        logger.removeHandler(handler)
        logger.setLevel(previous_level)

    logged = "\n".join(captured)
    assert response.status_code == 401
    assert wrong not in response.text
    assert TEST_PASSWORD not in response.text
    assert "argon2" not in response.text.lower()
    assert logged, "a failed login must be logged"
    assert wrong not in logged
    assert TEST_PASSWORD not in logged
    assert "argon2" not in logged.lower()


def test_24_the_stored_hash_is_argon2id_and_never_the_password(new_client, auth_env) -> None:
    from sqlalchemy import text

    client: TestClient = new_client()
    sign_in(client, auth_env.sandbox.username("analyst"))
    with auth_env.engine.connect() as connection:
        stored = connection.execute(
            text("SELECT password_hash FROM app.users WHERE username = :username"),
            {"username": auth_env.sandbox.username("analyst")},
        ).scalar_one()

    assert stored.startswith("$argon2id$")
    assert TEST_PASSWORD not in stored


def test_25_every_auth_failure_uses_one_envelope(new_client, auth_env) -> None:
    client: TestClient = new_client()
    fetch_csrf(client)
    failures = [
        login(client, auth_env.sandbox.username("analyst"), "wrong"),
        login(client, "no-such-user", "wrong"),
        client.get("/v1/auth/me"),
    ]

    for response in failures:
        body = response.json()
        assert set(body) == {"code", "message", "trace_id"}, body
        assert body["trace_id"]
        assert response.headers.get("x-trace-id") == body["trace_id"]
        assert response.headers.get("content-type", "").startswith("application/json")
