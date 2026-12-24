"""Helpers shared by the API tests (no pytest fixtures here)."""

from __future__ import annotations

from fastapi import FastAPI, Query

from app.api.errors import ApiError
from app.config import Settings

# Port 59999 is closed, so a connection attempt fails immediately with a
# refusal instead of waiting for a timeout.
UNREACHABLE_PORT = "59999"

BASE_ENV: dict[str, str] = {
    "PARCELPROOF_ENV": "test",
    "API_PORT": "8000",
    "POSTGRES_HOST": "127.0.0.1",
    "POSTGRES_PORT": UNREACHABLE_PORT,
    "PARCELPROOF_DB_NAME": "parcelproof",
    "PARCELPROOF_APP_USER": "parcelproof_app",
    "PARCELPROOF_APP_PASSWORD": "unit-test-db-password",
    "API_SESSION_SECRET": "s" * 48,
    "API_CSRF_SECRET": "c" * 48,
    "PARCELPROOF_LOG_LEVEL": "critical",
}


def make_settings(**overrides: str) -> Settings:
    """Validated settings for a test, with optional per-test overrides."""
    env = dict(BASE_ENV)
    env.update(overrides)
    return Settings.from_env(env)


def add_probe_routes(app: FastAPI) -> None:
    """Attach throwing routes that exercise the error handlers.

    They are excluded from the OpenAPI document so the contract stays clean.
    """

    def make_handler(status_code: int, code: str):
        def handler() -> None:
            raise ApiError(status_code=status_code, code=code, message="Probe failure.")

        return handler

    for status_code, code in (
        (401, "UNAUTHENTICATED"),
        (403, "FORBIDDEN"),
        (409, "CONFLICT"),
        (410, "EXPIRED"),
        (413, "PAYLOAD_TOO_LARGE"),
    ):
        app.add_api_route(
            f"/_probe/errors/{status_code}",
            make_handler(status_code, code),
            methods=["GET"],
            include_in_schema=False,
        )

    def boom() -> None:
        raise RuntimeError("internal detail that must never reach a client")

    app.add_api_route("/_probe/errors/500", boom, methods=["GET"], include_in_schema=False)

    def validation_probe(limit: int = Query(default=10, ge=1, le=100)) -> dict[str, int]:
        return {"limit": limit}

    app.add_api_route("/_probe/validation", validation_probe, methods=["GET"], include_in_schema=False)
