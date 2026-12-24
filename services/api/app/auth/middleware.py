"""Browser request protection: origin and anti-forgery (B05, STEP 5).

Applied to every unsafe method on the browser surface, so a future route inherits
the protection instead of having to remember it:

1. the `Origin` header must be one of the configured origins;
2. the `X-CSRF-Token` header must equal the `pp_csrf` cookie (double submit);
3. when a session cookie is present, the token must also equal the value derived
   from that session, so a token from another session is useless.

`/internal` and `/health` are exempt: the first is a machine surface guarded by a
service credential, the second is read-only and unauthenticated.

There is no CORS middleware on purpose. The desk is served from the same origin as
the API, so no cross-origin response headers are ever added.
"""

from __future__ import annotations

from http.cookiejar import Cookie
from http.cookies import CookieError, SimpleCookie

from starlette.datastructures import Headers, MutableHeaders
from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from app.api.errors import EXTRA_CODES
from app.auth.cookies import CSRF_COOKIE, CSRF_HEADER, SESSION_COOKIE
from app.auth.service_auth import SERVICE_SCHEME, split_authorization
from app.auth.tokens import constant_time_equals, csrf_for_session
from app.config import Settings
from app.observability.trace import current_trace_id, generate_trace_id

SAFE_METHODS = frozenset({"GET", "HEAD", "OPTIONS", "TRACE"})
EXEMPT_PREFIXES = ("/internal", "/health")


def _cookie_value(raw_cookie_header: str | None, name: str) -> str | None:
    if not raw_cookie_header:
        return None
    jar: SimpleCookie = SimpleCookie()
    try:
        jar.load(raw_cookie_header)
    except CookieError:
        return None
    morsel: Cookie | None = jar.get(name)  # type: ignore[assignment]
    return morsel.value if morsel is not None else None


class BrowserSecurityMiddleware:
    """Reject unsafe browser requests without a valid origin and CSRF token."""

    def __init__(self, app: ASGIApp, settings: Settings) -> None:
        self.app = app
        self.settings = settings
        self.origins = frozenset(origin.rstrip("/") for origin in settings.allowed_origins)

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http" or not self._is_protected(scope):
            await self.app(scope, receive, send)
            return

        headers = Headers(scope=scope)
        origin = (headers.get("origin") or "").rstrip("/")
        if not origin or origin not in self.origins:
            await self._reject(scope, receive, send, "ORIGIN_NOT_ALLOWED")
            return

        if not self._csrf_ok(scope, headers):
            await self._reject(scope, receive, send, "CSRF_TOKEN_INVALID")
            return

        await self.app(scope, receive, send)

    def _is_protected(self, scope: Scope) -> bool:
        if scope["method"].upper() in SAFE_METHODS:
            return False
        path = scope.get("path", "")
        if path.startswith(EXEMPT_PREFIXES):
            return False
        # A machine caller is authorised by its credential, not by a browser token.
        parts = split_authorization(Headers(scope=scope).get("authorization"))
        return not (parts and parts[0].lower() == SERVICE_SCHEME.lower())

    def _csrf_ok(self, scope: Scope, headers: Headers) -> bool:
        presented = headers.get(CSRF_HEADER.lower())
        cookie_token = _cookie_value(headers.get("cookie"), CSRF_COOKIE)
        if not presented or not cookie_token:
            return False
        if not constant_time_equals(presented, cookie_token):
            return False
        session_token = _cookie_value(headers.get("cookie"), SESSION_COOKIE)
        if session_token:
            expected = csrf_for_session(session_token, self.settings.csrf_secret.get_secret_value())
            if not constant_time_equals(presented, expected):
                return False
        return True

    async def _reject(self, scope: Scope, receive: Receive, send: Send, code: str) -> None:
        entry = EXTRA_CODES[code]
        body = {
            "code": entry.spec.code,
            "message": entry.spec.message,
            "trace_id": current_trace_id() or generate_trace_id(),
        }
        response = JSONResponse(status_code=entry.status, content=body)

        async def send_with_no_store(message: Message) -> None:
            if message["type"] == "http.response.start":
                MutableHeaders(scope=message)["Cache-Control"] = "no-store"
            await send(message)

        await response(scope, receive, send_with_no_store)
