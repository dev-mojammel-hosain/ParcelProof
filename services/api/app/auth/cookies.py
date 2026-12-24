"""Cookie policy for the browser surface (B05).

Every cookie is `Secure`, because B06 terminates TLS and the desk only ever runs
on an HTTPS origin. Tests therefore speak HTTPS to the test client rather than
weakening this setting: a `Secure` cookie is not a test inconvenience, it is the
requirement.

The session cookie is `HttpOnly`, so page scripts cannot read the token. The CSRF
cookie is deliberately readable — double-submit needs the page to echo it into a
header — and contains nothing reusable on its own.
"""

from __future__ import annotations

from starlette.responses import Response

SESSION_COOKIE = "pp_session"
CSRF_COOKIE = "pp_csrf"
CSRF_HEADER = "X-CSRF-Token"

COOKIE_PATH = "/"
#: Lax keeps top-level navigation working while blocking cross-site subrequests.
COOKIE_SAMESITE = "lax"
COOKIE_SECURE = True


def set_session_cookie(response: Response, token: str, max_age_seconds: int) -> None:
    response.set_cookie(
        SESSION_COOKIE,
        token,
        max_age=max_age_seconds,
        path=COOKIE_PATH,
        httponly=True,
        secure=COOKIE_SECURE,
        samesite=COOKIE_SAMESITE,
    )


def clear_session_cookie(response: Response) -> None:
    response.delete_cookie(
        SESSION_COOKIE,
        path=COOKIE_PATH,
        httponly=True,
        secure=COOKIE_SECURE,
        samesite=COOKIE_SAMESITE,
    )


def set_csrf_cookie(response: Response, token: str, max_age_seconds: int) -> None:
    response.set_cookie(
        CSRF_COOKIE,
        token,
        max_age=max_age_seconds,
        path=COOKIE_PATH,
        httponly=False,
        secure=COOKIE_SECURE,
        samesite=COOKIE_SAMESITE,
    )


def clear_csrf_cookie(response: Response) -> None:
    response.delete_cookie(
        CSRF_COOKIE,
        path=COOKIE_PATH,
        httponly=False,
        secure=COOKIE_SECURE,
        samesite=COOKIE_SAMESITE,
    )
