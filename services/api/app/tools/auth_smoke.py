"""Live smoke check against a running API (B05, evidence helper).

Talks HTTP to a base URL and prints one line per probe. It never sends a password:
the fixtures own those, so this only asserts the guards that need no credential.

Run inside the api image, on the internal network:

    python -m app.tools.auth_smoke http://api:8000
"""

from __future__ import annotations

import json
import sys
import urllib.error
import urllib.request

ORIGIN = "https://localhost:8443"


def checked_base(value: str) -> str:
    """Only http(s) is a valid target, so no other scheme can be handed to urllib."""
    if not value.startswith(("http://", "https://")):
        raise SystemExit("base URL must start with http:// or https://")
    return value.rstrip("/")


def _request(url: str, *, method: str = "GET", body: dict | None = None, headers: dict | None = None):
    data = json.dumps(body).encode() if body is not None else None
    # The scheme is checked by `checked_base`; this is an operator tool, not a
    # request handler, so the audit rule is satisfied by that guard.
    request = urllib.request.Request(url, data=data, method=method)  # noqa: S310
    for key, value in (headers or {}).items():
        request.add_header(key, value)
    if data is not None:
        request.add_header("Content-Type", "application/json")
    try:
        with urllib.request.urlopen(request, timeout=10) as response:  # noqa: S310
            return response.status, response.read().decode(), response.headers
    except urllib.error.HTTPError as error:
        return error.code, error.read().decode(), error.headers


def main(argv: list[str]) -> int:
    base = checked_base(argv[1] if len(argv) > 1 else "http://api:8000")
    failures = 0

    status, body, headers = _request(f"{base}/v1/auth/csrf", headers={"Origin": ORIGIN})
    reported = "ok" if status == 200 else "fail"
    print(f"[{reported}] csrf issues a token: status={status}")
    failures += status != 200
    token = json.loads(body)["csrf_token"] if status == 200 else ""

    # Double submit: the cookie and the header must carry the same value.
    set_cookie = headers.get("set-cookie") or ""
    cookie = set_cookie.split(";", 1)[0] if set_cookie.startswith("pp_csrf=") else ""
    print(
        f"[{'ok' if 'Secure' in set_cookie and 'HttpOnly' not in set_cookie else 'fail'}] csrf cookie is Secure and readable"
    )
    failures += not ("Secure" in set_cookie and "HttpOnly" not in set_cookie)

    status, body, _ = _request(
        f"{base}/v1/auth/login",
        method="POST",
        body={"username": "analyst", "password": "not-a-real-password"},
        headers={"Origin": ORIGIN, "X-CSRF-Token": token, "Cookie": cookie},
    )
    code = json.loads(body).get("code") if body else None
    reported = "ok" if status == 401 and code == "INVALID_CREDENTIALS" else "fail"
    print(f"[{reported}] wrong password is refused generically: status={status} code={code}")
    failures += reported == "fail"

    status, body, _ = _request(
        f"{base}/v1/auth/login",
        method="POST",
        body={"username": "analyst", "password": "irrelevant"},
        headers={"X-CSRF-Token": token},
    )
    code = json.loads(body).get("code") if body else None
    reported = "ok" if status == 403 and code == "ORIGIN_NOT_ALLOWED" else "fail"
    print(f"[{reported}] a missing origin is refused: status={status} code={code}")
    failures += reported == "fail"

    status, body, _ = _request(f"{base}/v1/auth/me")
    code = json.loads(body).get("code") if body else None
    reported = "ok" if status == 401 and code == "UNAUTHENTICATED" else "fail"
    print(f"[{reported}] anonymous /me is refused: status={status} code={code}")
    failures += reported == "fail"

    status, body, _ = _request(f"{base}/internal/whoami")
    code = json.loads(body).get("code") if body else None
    reported = "ok" if status == 401 and code == "SERVICE_UNAUTHENTICATED" else "fail"
    print(f"[{reported}] anonymous /internal/whoami is refused: status={status} code={code}")
    failures += reported == "fail"

    status, _, _ = _request(f"{base}/health/ready")
    reported = "ok" if status == 200 else "fail"
    print(f"[{reported}] readiness still answers: status={status}")
    failures += status != 200

    print(f"failures={failures}")
    return 1 if failures else 0


if __name__ == "__main__":  # pragma: no cover - operator tool
    raise SystemExit(main(sys.argv))
