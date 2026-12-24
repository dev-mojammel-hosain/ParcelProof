"""Shared fixtures.

Most tests point the API at a port nothing listens on, so they are fast and
deterministic. Tests that need the real database use the `live_*` fixtures and
the container's own environment.
"""

from __future__ import annotations

import os
from collections.abc import Callable, Iterator
from dataclasses import dataclass

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy.engine import Engine

from app.config import Settings
from app.main import create_app
from tests.auth_support import (
    FakeClock,
    Sandbox,
    auth_settings,
    create_sandbox,
    destroy_sandbox,
    owner_engine,
    sandbox_client,
)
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


@dataclass
class AuthEnvironment:
    """Everything a B05 test needs: real rows, pinned settings, a driven clock."""

    settings: Settings
    sandbox: Sandbox
    clock: FakeClock
    engine: Engine


@pytest.fixture
def auth_env(live_settings: Settings) -> Iterator[AuthEnvironment]:
    """Create the sandbox rows, then remove them even if the test fails."""
    engine = owner_engine()
    sandbox = create_sandbox(engine)
    try:
        yield AuthEnvironment(
            settings=auth_settings(live_settings),
            sandbox=sandbox,
            clock=FakeClock(),
            engine=engine,
        )
    finally:
        destroy_sandbox(engine, sandbox)
        engine.dispose()


@pytest.fixture
def new_client(auth_env: AuthEnvironment) -> Iterator[Callable[[], TestClient]]:
    """A factory for independent browser sessions over HTTPS."""
    opened: list = []

    def make() -> TestClient:
        context = sandbox_client(auth_env.settings, auth_env.clock)
        client = context.__enter__()
        opened.append(context)
        return client

    try:
        yield make
    finally:
        for context in opened:
            context.__exit__(None, None, None)
