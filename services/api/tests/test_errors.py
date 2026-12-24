"""Error envelope: shape, status mapping and absence of leaked detail."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

ENVELOPE_KEYS = {"code", "message", "trace_id"}


def assert_envelope(response, status_code: int, code: str) -> dict:
    assert response.status_code == status_code, response.text
    body = response.json()
    assert set(body) >= ENVELOPE_KEYS, body
    assert body["code"] == code
    assert isinstance(body["message"], str) and body["message"]
    assert isinstance(body["trace_id"], str) and body["trace_id"]
    assert response.headers["x-trace-id"] == body["trace_id"]
    return body


def test_unknown_route_returns_the_envelope(client: TestClient) -> None:
    body = assert_envelope(client.get("/v1/does-not-exist"), 404, "NOT_FOUND")
    assert "does-not-exist" not in body["message"]


def test_root_returns_the_envelope(client: TestClient) -> None:
    assert_envelope(client.get("/"), 404, "NOT_FOUND")


def test_wrong_method_returns_the_envelope(client: TestClient) -> None:
    assert_envelope(client.post("/health/live"), 405, "METHOD_NOT_ALLOWED")


def test_validation_failure_returns_422_without_echoing_the_input(probe_client: TestClient) -> None:
    response = probe_client.get("/_probe/validation", params={"limit": "not-a-number"})

    body = assert_envelope(response, 422, "VALIDATION_FAILED")
    errors = body["errors"]
    assert errors and isinstance(errors, list)
    assert all({"loc", "type", "msg"} <= set(item) for item in errors)
    # The submitted value must not be echoed back.
    assert "not-a-number" not in response.text
    assert "input" not in response.text


def test_unhandled_exception_returns_500_without_internal_detail(probe_client: TestClient) -> None:
    response = probe_client.get("/_probe/errors/500")

    body = assert_envelope(response, 500, "INTERNAL_ERROR")
    assert "internal detail" not in response.text
    assert "RuntimeError" not in response.text
    assert body["message"] == "An unexpected error occurred."


@pytest.mark.parametrize(
    ("status_code", "code"),
    [
        (401, "UNAUTHENTICATED"),
        (403, "FORBIDDEN"),
        (409, "CONFLICT"),
        (410, "EXPIRED"),
        (413, "PAYLOAD_TOO_LARGE"),
    ],
)
def test_api_error_maps_every_documented_status(probe_client: TestClient, status_code: int, code: str) -> None:
    assert_envelope(probe_client.get(f"/_probe/errors/{status_code}"), status_code, code)


def test_oversized_body_returns_413() -> None:
    from fastapi.testclient import TestClient as Client

    from app.main import create_app
    from tests.support import make_settings

    settings = make_settings(PARCELPROOF_MAX_REQUEST_BYTES="1024")
    with Client(create_app(settings)) as client:
        response = client.post(
            "/health/live",
            content=b"x" * 2048,
            headers={"content-type": "application/json"},
        )

    # The limit is enforced before routing, so the method does not matter.
    assert response.status_code == 413
    assert response.json()["code"] == "PAYLOAD_TOO_LARGE"


def test_a_body_within_the_limit_is_not_rejected(client: TestClient) -> None:
    response = client.post("/health/live", content=b"{}", headers={"content-type": "application/json"})
    # 405 (method), never 413: the guard must not block legitimate bodies.
    assert response.status_code == 405
