"""Structured logging: one JSON line per record, sensitive values redacted."""

from __future__ import annotations

import io
import json
import logging

import pytest

from app.observability.logging import JsonLogFormatter, configure_logging, redact_text
from app.observability.trace import trace_id_var


@pytest.mark.parametrize(
    ("raw", "secret"),
    [
        ("connect password=hunter2 user=app", "hunter2"),
        ('payload {"token": "abc123secret"}', "abc123secret"),
        ("header Authorization: Bearer eyJhbGciOi.payload.sig", "eyJhbGciOi.payload.sig"),
        ("dsn postgresql://parcelproof_app:s3cr3t@db:5432/parcelproof", "s3cr3t"),
        ("cookie session=deadbeefvalue", "deadbeefvalue"),
        ("api_key=key-123456", "key-123456"),
        ("csrf_token: 'tok-value'", "tok-value"),
    ],
)
def test_redact_text_masks_sensitive_values(raw: str, secret: str) -> None:
    redacted = redact_text(raw)

    assert secret not in redacted
    assert "[REDACTED]" in redacted


def test_redact_text_keeps_ordinary_text() -> None:
    message = "GET /health/ready 503 in 12ms merchant C-1042"
    assert redact_text(message) == message


def test_formatter_writes_one_json_object_with_the_trace_id() -> None:
    stream = io.StringIO()
    handler = logging.StreamHandler(stream)
    handler.setFormatter(JsonLogFormatter())
    logger = logging.getLogger("parcelproof.test.formatter")
    logger.handlers = [handler]
    logger.propagate = False
    logger.setLevel(logging.INFO)

    token = trace_id_var.set("trace-for-the-log-line")
    try:
        logger.info("request finished", extra={"status": 200, "duration_ms": 4})
    finally:
        trace_id_var.reset(token)

    lines = stream.getvalue().strip().splitlines()
    assert len(lines) == 1
    record = json.loads(lines[0])
    assert record["message"] == "request finished"
    assert record["level"] == "INFO"
    assert record["logger"] == "parcelproof.test.formatter"
    assert record["trace_id"] == "trace-for-the-log-line"
    assert record["status"] == 200
    assert record["duration_ms"] == 4
    assert "ts" in record


def test_formatter_redacts_the_message_and_extras() -> None:
    stream = io.StringIO()
    handler = logging.StreamHandler(stream)
    handler.setFormatter(JsonLogFormatter())
    logger = logging.getLogger("parcelproof.test.redaction")
    logger.handlers = [handler]
    logger.propagate = False
    logger.setLevel(logging.INFO)

    logger.info("connecting with password=hunter2", extra={"dsn": "postgresql://u:pw-secret@db/app"})

    output = stream.getvalue()
    assert "hunter2" not in output
    assert "pw-secret" not in output
    assert "[REDACTED]" in output
    json.loads(output.strip())


def test_formatter_survives_a_missing_trace_id() -> None:
    stream = io.StringIO()
    handler = logging.StreamHandler(stream)
    handler.setFormatter(JsonLogFormatter())
    logger = logging.getLogger("parcelproof.test.no-trace")
    logger.handlers = [handler]
    logger.propagate = False
    logger.setLevel(logging.INFO)

    logger.info("background work")

    record = json.loads(stream.getvalue().strip())
    assert record["trace_id"] is None


def test_configure_logging_silences_uvicorn_access_lines() -> None:
    # The middleware writes one structured line per request; uvicorn's access
    # line would duplicate it and add the client address.
    configure_logging("critical")

    access_logger = logging.getLogger("uvicorn.access")
    assert access_logger.disabled is True
    assert access_logger.propagate is False

    configure_logging("critical")
