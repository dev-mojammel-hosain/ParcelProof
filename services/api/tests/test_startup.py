"""Application factory and lifespan behaviour."""

from __future__ import annotations

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.config import ConfigError
from app.main import create_app
from tests.support import BASE_ENV, make_settings


def test_factory_returns_a_configured_application() -> None:
    application = create_app(make_settings())

    assert isinstance(application, FastAPI)
    assert application.title == "ParcelProof API"
    assert application.version == "0.1.0"


def test_startup_builds_the_database_handle_and_shutdown_disposes_it() -> None:
    application = create_app(make_settings())

    with TestClient(application) as client:
        database = application.state.database
        assert database is not None
        assert database.disposed is False
        assert client.get("/health/live").status_code == 200

    assert database.disposed is True


def test_the_application_can_start_and_stop_twice() -> None:
    application = create_app(make_settings())

    with TestClient(application) as first:
        assert first.get("/health/live").status_code == 200
    with TestClient(application) as second:
        assert second.get("/health/live").status_code == 200


def test_factory_reads_the_process_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    for key, value in BASE_ENV.items():
        monkeypatch.setenv(key, value)

    application = create_app()

    assert application.state.settings.api_port == 8000


def test_factory_refuses_to_start_without_required_settings(monkeypatch: pytest.MonkeyPatch) -> None:
    for key, value in BASE_ENV.items():
        monkeypatch.setenv(key, value)
    monkeypatch.delenv("API_CSRF_SECRET", raising=False)

    with pytest.raises(ConfigError) as caught:
        create_app()

    assert "API_CSRF_SECRET" in str(caught.value)
    assert BASE_ENV["API_SESSION_SECRET"] not in str(caught.value)


def test_health_routes_are_exactly_the_expected_set() -> None:
    paths = create_app(make_settings()).openapi()["paths"]
    health_paths = sorted(path for path in paths if path.startswith("/health/"))

    assert health_paths == ["/health/live", "/health/ready"]
