"""Shared fixtures.

Most tests point the API at a port nothing listens on, so they are fast and
deterministic. Tests that need the real database use the `live_*` fixtures and
the container's own environment.
"""

from __future__ import annotations

import os
from collections.abc import Iterator

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app
from tests.support import add_probe_routes, make_settings


@pytest.fixture
def settings() -> Settings:
    return make_settings()


@pytest.fixture
def app(settings: Settings) -> FastAPI:
    return create_app(settings)


@pytest.fixture
def client(app: FastAPI) -> Iterator[TestClient]:
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture
def live_settings() -> Settings:
    """Settings taken from the container environment (the real database)."""
    return Settings.from_env(os.environ)


@pytest.fixture
def live_client(live_settings: Settings) -> Iterator[TestClient]:
    with TestClient(create_app(live_settings)) as test_client:
        yield test_client


@pytest.fixture
def probe_client(settings: Settings) -> Iterator[TestClient]:
    application = create_app(settings)
    add_probe_routes(application)
    # raise_server_exceptions=False lets the 500 handler produce a response.
    with TestClient(application, raise_server_exceptions=False) as test_client:
        yield test_client
