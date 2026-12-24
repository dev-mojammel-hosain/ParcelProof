"""Application factory (B03).

`create_app` is used as a uvicorn factory (`--factory`) so configuration errors
surface as a logged startup failure rather than an import-time traceback.
"""

from __future__ import annotations

import logging
import os
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from starlette.datastructures import Headers
from starlette.responses import JSONResponse

from app import __version__
from app.api.errors import ERROR_CODES, install_error_handlers
from app.api.health import router as health_router
from app.api.internal import router as internal_router
from app.auth.middleware import BrowserSecurityMiddleware
from app.auth.router import router as auth_router
from app.auth.sessions import SessionService
from app.auth.throttle import LoginThrottle
from app.config import Settings
from app.db.engine import Database
from app.db.session import make_session_factory
from app.observability.logging import configure_logging
from app.observability.trace import TraceMiddleware, current_trace_id, generate_trace_id

_logger = logging.getLogger("parcelproof.api")

APPLICATION_TITLE = "ParcelProof API"


class RequestSizeLimitMiddleware:
    """Reject an oversized body before it is read (413, TDD §5).

    Only the declared `Content-Length` is inspected: the body is never buffered,
    so the limit costs no memory.
    """

    def __init__(self, app, max_bytes: int) -> None:
        self.app = app
        self.max_bytes = max_bytes

    async def __call__(self, scope, receive, send) -> None:
        if scope["type"] == "http":
            declared = Headers(scope=scope).get("content-length")
            if declared is not None:
                try:
                    length = int(declared)
                except ValueError:
                    length = None
                if length is not None and length > self.max_bytes:
                    spec = ERROR_CODES[413]
                    body = {
                        "code": spec.code,
                        "message": spec.message,
                        "trace_id": current_trace_id() or generate_trace_id(),
                    }
                    await JSONResponse(status_code=413, content=body)(scope, receive, send)
                    return
        await self.app(scope, receive, send)


def create_app(settings: Settings | None = None) -> FastAPI:
    """Build the application. `settings` defaults to the process environment."""
    resolved = settings if settings is not None else Settings.from_env(os.environ)
    configure_logging(resolved.log_level)

    @asynccontextmanager
    async def lifespan(application: FastAPI) -> AsyncIterator[None]:
        application.state.database = Database(resolved)
        # One session per request, created from the startup engine.
        application.state.session_factory = make_session_factory(application.state.database.engine)
        _logger.info(
            "api.startup",
            extra={
                "environment": resolved.environment,
                "version": resolved.version,
                "database": resolved.safe_database_url(),
                "expected_schema_revision": resolved.expected_schema_revision,
            },
        )
        try:
            yield
        finally:
            application.state.database.dispose()
            _logger.info("api.shutdown")

    application = FastAPI(
        title=APPLICATION_TITLE,
        version=resolved.version,
        summary="Local cash-on-delivery dispute desk. One merchant, sandbox data only.",
        lifespan=lifespan,
    )
    application.state.settings = resolved
    # Sessions and throttling are plain objects on the app, so a test can replace
    # them with a controlled clock without touching production behaviour.
    application.state.session_service = SessionService(resolved)
    application.state.login_throttle = LoginThrottle(
        max_failures=resolved.login_max_failures,
        window_seconds=resolved.login_window_seconds,
        lockout_seconds=resolved.login_lockout_seconds,
    )

    # Added first, so TraceMiddleware wraps it and every response — including a
    # rejected body — carries X-Trace-ID.
    application.add_middleware(RequestSizeLimitMiddleware, max_bytes=resolved.max_request_bytes)
    # Origin and anti-forgery run before the body is bounded: a forged request is
    # refused without reading anything.
    application.add_middleware(BrowserSecurityMiddleware, settings=resolved)
    application.add_middleware(TraceMiddleware)

    install_error_handlers(application)
    application.include_router(health_router)
    application.include_router(auth_router)
    application.include_router(internal_router)
    return application


__all__ = ["APPLICATION_TITLE", "__version__", "create_app"]
