"""Login throttling (B05, S-14).

Scenario 14. The lockout is driven by a controlled clock, so the test never sleeps
and never depends on wall-clock timing.
"""

from __future__ import annotations

from fastapi.testclient import TestClient

from tests.auth_support import TEST_PASSWORD, fetch_csrf, login, sign_in


def test_14_repeated_failures_lock_the_identity_out(new_client, auth_env) -> None:
    client: TestClient = new_client()
    fetch_csrf(client)
    username = auth_env.sandbox.username("analyst")

    for _ in range(5):
        attempt = login(client, username, "wrong-password")
        assert attempt.status_code == 401

    # The sixth attempt is refused before the password is even checked.
    locked = login(client, username, TEST_PASSWORD)
    assert locked.status_code == 429
    assert locked.json()["code"] == "TOO_MANY_ATTEMPTS"
    assert "Try again" in locked.json()["message"]


def test_14_the_lock_expires_after_the_configured_window(new_client, auth_env) -> None:
    client: TestClient = new_client()
    fetch_csrf(client)
    username = auth_env.sandbox.username("reviewer")

    for _ in range(5):
        login(client, username, "wrong-password")
    assert login(client, username, TEST_PASSWORD).status_code == 429

    auth_env.clock.advance(seconds=61)
    recovered = login(client, username, TEST_PASSWORD)
    assert recovered.status_code == 200
    assert recovered.json()["role"] == "reviewer"


def test_14_one_identity_cannot_lock_out_another(new_client, auth_env) -> None:
    """The bucket is per identity and caller, so a spray cannot deny service."""
    client: TestClient = new_client()
    fetch_csrf(client)

    for _ in range(5):
        login(client, auth_env.sandbox.username("analyst"), "wrong-password")
    assert login(client, auth_env.sandbox.username("analyst"), TEST_PASSWORD).status_code == 429

    other: TestClient = new_client()
    assert sign_in(other, auth_env.sandbox.username("lead")).status_code == 200


def test_14_a_successful_login_clears_the_failure_history(new_client, auth_env) -> None:
    client: TestClient = new_client()
    fetch_csrf(client)
    username = auth_env.sandbox.username("lead")

    for _ in range(4):
        login(client, username, "wrong-password")
    assert login(client, username, TEST_PASSWORD).status_code == 200

    # Four fresh failures must not immediately re-trigger a lockout.
    for _ in range(4):
        assert login(client, username, "wrong-password").status_code == 401
    assert login(client, username, TEST_PASSWORD).status_code == 200
