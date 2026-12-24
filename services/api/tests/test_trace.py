"""Request correlation: inbound validation, generation and echo."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from app.observability.trace import (
    TRACE_ID_HEADER,
    generate_trace_id,
    is_valid_trace_id,
    resolve_trace_id,
)


def test_generated_ids_are_32_lowercase_hex_characters() -> None:
    trace_id = generate_trace_id()

    assert len(trace_id) == 32
    assert trace_id == trace_id.lower()
    assert is_valid_trace_id(trace_id)


def test_two_generated_ids_differ() -> None:
    assert generate_trace_id() != generate_trace_id()


@pytest.mark.parametrize(
    "value",
    ["0123456789abcdef0123456789abcdef", "abc-123_XYZ.9", "a" * 64],
)
def test_valid_inbound_ids(value: str) -> None:
    assert is_valid_trace_id(value)


@pytest.mark.parametrize(
    "value",
    ["", "short", "spaces are not allowed", "semi;colon", "a" * 65, "new\nline", "unicode-\u00e9"],
)
def test_invalid_inbound_ids(value: str) -> None:
    assert not is_valid_trace_id(value)


def test_resolve_keeps_a_valid_inbound_id() -> None:
    assert resolve_trace_id("abc12345-valid") == "abc12345-valid"


def test_resolve_replaces_an_invalid_inbound_id() -> None:
    resolved = resolve_trace_id("bad id")
    assert resolved != "bad id"
    assert is_valid_trace_id(resolved)


def test_response_echoes_a_valid_inbound_trace_id(client: TestClient) -> None:
    response = client.get("/health/live", headers={TRACE_ID_HEADER: "client-supplied-0001"})

    assert response.headers[TRACE_ID_HEADER.lower()] == "client-supplied-0001"


def test_response_generates_and_echoes_when_the_header_is_absent(client: TestClient) -> None:
    response = client.get("/health/live")

    assert is_valid_trace_id(response.headers[TRACE_ID_HEADER.lower()])


def test_invalid_inbound_header_is_not_echoed(client: TestClient) -> None:
    response = client.get("/health/live", headers={TRACE_ID_HEADER: "bad id"})

    echoed = response.headers[TRACE_ID_HEADER.lower()]
    assert echoed != "bad id"
    assert is_valid_trace_id(echoed)


def test_error_responses_carry_the_same_trace_id_in_body_and_header(client: TestClient) -> None:
    response = client.get("/nope", headers={TRACE_ID_HEADER: "error-trace-0001"})

    assert response.status_code == 404
    assert response.json()["trace_id"] == "error-trace-0001"
    assert response.headers[TRACE_ID_HEADER.lower()] == "error-trace-0001"


def test_each_request_gets_its_own_trace_id(client: TestClient) -> None:
    first = client.get("/health/live").headers[TRACE_ID_HEADER.lower()]
    second = client.get("/health/live").headers[TRACE_ID_HEADER.lower()]

    assert first != second
