"""Opaque tokens: sessions, CSRF and service credentials (B05).

Nothing here is reversible. Only a SHA-256 of a session token or a service secret
reaches the database, so a database copy cannot be replayed.

The CSRF token is *derived* from the session token rather than stored: the client
presents the session cookie on every request, so the server can recompute the
expected value. Rotation at login therefore rotates the CSRF token for free.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import secrets
import uuid

SESSION_TOKEN_BYTES = 32
CSRF_TOKEN_BYTES = 32
SERVICE_SECRET_BYTES = 32

#: Service tokens are recognisable on sight, so a leaked one is identifiable.
SERVICE_PREFIX = "pps_"
SERVICE_SEPARATOR = "."


def new_session_token() -> str:
    """A fresh, high-entropy session token (URL-safe, 43 characters)."""
    return secrets.token_urlsafe(SESSION_TOKEN_BYTES)


def new_csrf_token() -> str:
    """A pre-session CSRF token, used before a session exists."""
    return secrets.token_urlsafe(CSRF_TOKEN_BYTES)


def digest(value: str) -> str:
    """SHA-256 hex. The only form of a secret that is ever persisted."""
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


session_token_hash = digest
service_secret_hash = digest


def csrf_for_session(session_token: str, csrf_secret: str) -> str:
    """The CSRF token bound to one session, derived with the application secret."""
    mac = hmac.new(csrf_secret.encode("utf-8"), session_token.encode("utf-8"), hashlib.sha256).digest()
    return base64.urlsafe_b64encode(mac).decode("ascii").rstrip("=")


def constant_time_equals(left: str, right: str) -> bool:
    """Compare two strings without leaking their content through timing."""
    return hmac.compare_digest(left.encode("utf-8"), right.encode("utf-8"))


def new_service_secret() -> str:
    return secrets.token_urlsafe(SERVICE_SECRET_BYTES)


def build_service_token(credential_id: uuid.UUID, secret: str) -> str:
    """`pps_<credential id hex>.<secret>` — the literal a caller sends."""
    return f"{SERVICE_PREFIX}{credential_id.hex}{SERVICE_SEPARATOR}{secret}"


def parse_service_token(token: str) -> tuple[uuid.UUID, str] | None:
    """Split a service token, or return None when it is not shaped like one."""
    if not token.startswith(SERVICE_PREFIX):
        return None
    body = token[len(SERVICE_PREFIX) :]
    if SERVICE_SEPARATOR not in body:
        return None
    identifier, _, secret = body.partition(SERVICE_SEPARATOR)
    if not secret:
        return None
    try:
        return uuid.UUID(hex=identifier), secret
    except ValueError:
        return None
