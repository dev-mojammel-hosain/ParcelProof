"""The OpenAPI document and the reason-code contract must be reproducible."""

from __future__ import annotations

import json
import os
from pathlib import Path

import pytest

from app.api.errors import contract_document
from app.main import create_app
from tests.support import make_settings

CONTRACTS_DIR = Path(os.environ.get("PARCELPROOF_CONTRACTS_DIR", "/contracts"))
OPENAPI_FILE = CONTRACTS_DIR / "openapi.json"
REASON_CODES_FILE = CONTRACTS_DIR / "reason-codes.json"


def canonical(document: object) -> str:
    return json.dumps(document, indent=2, sort_keys=True, ensure_ascii=False) + "\n"


def schema() -> dict:
    return create_app(make_settings()).openapi()


def test_health_routes_are_documented() -> None:
    paths = schema()["paths"]

    assert "/health/live" in paths
    assert "/health/ready" in paths
    assert paths["/health/live"]["get"]["tags"] == ["health"]


def test_probe_routes_and_internal_paths_are_not_documented() -> None:
    paths = schema()["paths"]
    assert not [path for path in paths if path.startswith("/_probe")]


def test_the_error_envelope_is_documented() -> None:
    document = schema()
    components = document["components"]["schemas"]

    assert "ErrorEnvelope" in components
    assert set(components["ErrorEnvelope"]["required"]) == {"code", "message", "trace_id"}

    ready = document["paths"]["/health/ready"]["get"]["responses"]
    assert "503" in ready
    assert ready["503"]["content"]["application/json"]["schema"]["$ref"].endswith("/ErrorEnvelope")


def test_generation_is_deterministic() -> None:
    assert canonical(schema()) == canonical(schema())


@pytest.mark.contract
def test_committed_openapi_matches_the_application() -> None:
    assert OPENAPI_FILE.exists(), f"missing contract file: {OPENAPI_FILE}"
    committed = OPENAPI_FILE.read_text(encoding="utf-8")

    if committed != canonical(schema()):
        pytest.fail(
            "contracts/openapi.json is out of date: run `npm run check -- --contract --update`",
        )


@pytest.mark.contract
def test_committed_reason_codes_match_the_application() -> None:
    assert REASON_CODES_FILE.exists(), f"missing contract file: {REASON_CODES_FILE}"
    committed = REASON_CODES_FILE.read_text(encoding="utf-8")

    assert committed == canonical(contract_document()), "contracts/reason-codes.json is out of date"


def test_reason_codes_cover_every_documented_status() -> None:
    document = contract_document()
    codes = {entry["code"] for entry in document["error_codes"]}

    for required in (
        "UNAUTHENTICATED",
        "FORBIDDEN",
        "NOT_FOUND",
        "CONFLICT",
        "EXPIRED",
        "PAYLOAD_TOO_LARGE",
        "VALIDATION_FAILED",
        "INTERNAL_ERROR",
        "DEPENDENCY_UNAVAILABLE",
    ):
        assert required in codes


def test_contract_files_contain_no_credentials() -> None:
    for path in (OPENAPI_FILE, REASON_CODES_FILE):
        text = path.read_text(encoding="utf-8")
        for fragment in ("password=", "postgresql://", "parcelproof_app:", "api_key"):
            assert fragment not in text
