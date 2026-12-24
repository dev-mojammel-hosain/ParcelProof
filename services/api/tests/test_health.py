"""GET /health/live and GET /health/ready."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app
from tests.support import make_settings


def test_live_returns_200_without_touching_the_database(client: TestClient) -> None:
    response = client.get("/health/live")

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["service"] == "parcelproof-api"
    assert body["version"] == "0.1.0"


def test_live_is_reachable_before_any_dependency_is_ready(client: TestClient) -> None:
    # The database is deliberately unreachable in this fixture.
    assert client.get("/health/ready").status_code == 503
    assert client.get("/health/live").status_code == 200


def test_ready_reports_503_when_the_database_is_unreachable(client: TestClient) -> None:
    response = client.get("/health/ready")

    assert response.status_code == 503
    body = response.json()
    assert body["code"] == "DEPENDENCY_UNAVAILABLE"
    assert body["message"]
    assert body["trace_id"]
    assert body["checks"]["database"]["status"] == "unavailable"
    assert body["checks"]["schema"]["status"] == "unknown"
    # No host, port, driver, credential or stack trace may reach the client.
    serialised = response.text.lower()
    for fragment in ("127.0.0.1", "59999", "psycopg", "traceback", "password", "unit-test-db-password"):
        assert fragment not in serialised


def test_ready_reports_the_configured_expectation_even_when_the_database_is_down() -> None:
    settings = make_settings(PARCELPROOF_EXPECTED_SCHEMA_REVISION="9999_deadbeef")
    with TestClient(create_app(settings)) as client:
        response = client.get("/health/ready")

    assert response.status_code == 503
    assert response.json()["checks"]["schema"]["expected"] == "9999_deadbeef"


@pytest.mark.live_db
def test_ready_returns_200_when_the_database_is_available(live_client: TestClient) -> None:
    response = live_client.get("/health/ready")

    assert response.status_code == 200, response.text
    body = response.json()
    assert body["status"] == "ready"
    assert body["checks"]["database"]["status"] == "ok"
    assert body["checks"]["database"]["latency_ms"] >= 0
    assert body["checks"]["schema"]["status"] in {"ok", "not_enforced", "missing"}


@pytest.mark.live_db
def test_ready_fails_when_the_expected_schema_revision_is_not_applied(live_settings: Settings) -> None:
    # B03 ships no migrations, so this revision cannot have been applied.
    strict = live_settings.model_copy(update={"expected_schema_revision": "9999_deadbeef"})
    with TestClient(create_app(strict)) as client:
        response = client.get("/health/ready")

    assert response.status_code == 503
    body = response.json()
    assert body["code"] == "SCHEMA_REVISION_MISMATCH"
    assert body["checks"]["database"]["status"] == "ok"
    assert body["checks"]["schema"]["status"] == "outdated"
    assert body["checks"]["schema"]["expected"] == "9999_deadbeef"
    # Readiness failing on schema must not leak the connection string.
    assert "password" not in response.text.lower()


@pytest.mark.live_db
def test_ready_reports_the_configured_schema_state(live_client: TestClient, live_settings: Settings) -> None:
    """B04 sets the expectation, so this asserts the enforced state.

    Before B04 the setting was empty and readiness reported `not_enforced`. Now
    that migrations exist, the same endpoint must report `ok` with the applied
    revision, or `not_enforced` again if the expectation is deliberately cleared.
    """
    body = live_client.get("/health/ready").json()
    schema = body["checks"]["schema"]
    configured = live_settings.expected_schema_revision

    assert schema["expected"] == configured
    if configured is None:
        assert schema["status"] == "not_enforced"
    else:
        assert schema["status"] == "ok"
        assert schema["revision"] == configured
