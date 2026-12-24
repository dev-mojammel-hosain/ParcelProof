"""Browser authentication routes (B05, TDD section 9).

Four endpoints, no business logic:

* `GET  /v1/auth/csrf`   issues a pre-session anti-forgery token;
* `POST /v1/auth/login`  verifies a password, rotates the session, sets cookies;
* `POST /v1/auth/logout` revokes the session and clears cookies;
* `GET  /v1/auth/me`     returns who the caller is and what they may do.

Login answers with one generic code for an unknown user, a wrong password, a
disabled account and an account with no active role: the client learns nothing
about which of those applied, and the response time does not differ either.
"""

from __future__ import annotations

import logging
import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Request, Response
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session as OrmSession

from app.api.errors import ApiError
from app.auth.cookies import (
    SESSION_COOKIE,
    clear_csrf_cookie,
    clear_session_cookie,
    set_csrf_cookie,
    set_session_cookie,
)
from app.auth.dependencies import Actor, client_address, current_actor, named_error, settings_of
from app.auth.passwords import hash_password, needs_rehash, spend_dummy_verification, verify_password
from app.auth.sessions import SessionService
from app.auth.throttle import LoginThrottle
from app.auth.tokens import csrf_for_session, new_csrf_token
from app.config import Settings
from app.db.models.identity import Membership, Merchant, User
from app.db.session import get_db

logger = logging.getLogger("parcelproof.api.auth")

router = APIRouter(prefix="/v1/auth", tags=["auth"])

DbSession = Annotated[OrmSession, Depends(get_db)]


class LoginRequest(BaseModel):
    username: str = Field(min_length=1, max_length=64, description="Sandbox identity name.")
    password: str = Field(min_length=1, max_length=256, description="Never logged, never echoed.")


class IdentityResponse(BaseModel):
    user_id: uuid.UUID
    username: str
    display_name: str
    merchant_ref: str
    role: str = Field(description="The single active desk role for this merchant.")
    capabilities: list[str] = Field(description="The PRD capabilities this role holds.")


class CsrfResponse(BaseModel):
    csrf_token: str = Field(description="Echo this in the X-CSRF-Token header.")


def _identity(actor: Actor) -> IdentityResponse:
    return IdentityResponse(
        user_id=actor.user_id,
        username=actor.username,
        display_name=actor.display_name,
        merchant_ref=actor.merchant_ref,
        role=actor.role,
        capabilities=sorted(str(capability) for capability in actor.capabilities),
    )


def _cookie_max_age(settings: Settings) -> int:
    return settings.session_absolute_hours * 3600


def _throttle_of(request: Request) -> LoginThrottle:
    return request.app.state.login_throttle


def _sessions_of(request: Request) -> SessionService:
    return request.app.state.session_service


def _reject_login(throttle: LoginThrottle, key: str, reason: str) -> ApiError:
    """Record a failure and return the one generic error the client sees."""
    locked = throttle.record_failure(key)
    logger.warning("auth.login_failed", extra={"reason": reason, "locked": locked})
    return named_error("INVALID_CREDENTIALS")


@router.get(
    "/csrf",
    response_model=CsrfResponse,
    summary="Issue an anti-forgery token",
    description=(
        "Sets the readable `pp_csrf` cookie and returns the same value. A browser "
        "must call this before its first mutation, including login."
    ),
)
def issue_csrf(request: Request, response: Response, db: DbSession) -> CsrfResponse:
    """Hand the caller the token its next mutation must present.

    With an active session that is the value derived from the session token, so
    the same token is valid for the life of the session. Without one it is a
    random pre-session token that only has to match its own cookie.
    """
    settings = settings_of(request)
    session_token = request.cookies.get(SESSION_COOKIE)
    token = new_csrf_token()
    if session_token and _sessions_of(request).resolve(db, session_token).active:
        token = csrf_for_session(session_token, settings.csrf_secret.get_secret_value())
    set_csrf_cookie(response, token, _cookie_max_age(settings))
    return CsrfResponse(csrf_token=token)


@router.post(
    "/login",
    response_model=IdentityResponse,
    summary="Sign in",
    responses={
        401: {"model": None, "description": "Unknown user, wrong password, disabled account or no active role."},
        429: {"model": None, "description": "Too many recent failures for this identity and address."},
    },
)
def login(payload: LoginRequest, request: Request, response: Response, db: DbSession) -> IdentityResponse:
    settings = settings_of(request)
    throttle = _throttle_of(request)
    key = throttle.key(payload.username, client_address(request))

    locked_for = throttle.remaining_lockout(key)
    if locked_for:
        raise ApiError(
            429,
            code="TOO_MANY_ATTEMPTS",
            message=f"Too many attempts. Try again in {locked_for} seconds.",
        )

    username = payload.username.strip()
    user = db.execute(select(User).where(User.username == username)).scalar_one_or_none()

    if user is None:
        # Same work as a real verification, so timing does not reveal existence.
        spend_dummy_verification(payload.password)
        raise _reject_login(throttle, key, "unknown_user")

    if not verify_password(user.password_hash, payload.password):
        raise _reject_login(throttle, key, "bad_password")

    if not user.is_active:
        raise _reject_login(throttle, key, "disabled_user")

    memberships = (
        db.execute(select(Membership).where(Membership.user_id == user.id, Membership.is_active.is_(True)))
        .scalars()
        .all()
    )
    if len(memberships) != 1:
        raise _reject_login(throttle, key, "no_active_membership")

    throttle.clear(key)

    # Session fixation: a session presented on the login request is discarded, so
    # the identifier the client ends up with is one it has never held before.
    previous = request.cookies.get(SESSION_COOKIE)
    if previous:
        _sessions_of(request).resolve_and_revoke(db, previous)

    if user.password_hash and needs_rehash(user.password_hash):
        user.password_hash = hash_password(payload.password)

    issued = _sessions_of(request).issue(db, user.id)
    max_age = _cookie_max_age(settings)
    set_session_cookie(response, issued.token, max_age)
    set_csrf_cookie(
        response,
        csrf_for_session(issued.token, settings.csrf_secret.get_secret_value()),
        max_age,
    )

    logger.info("auth.login", extra={"username": user.username, "role": memberships[0].role})
    merchant = db.get(Merchant, memberships[0].merchant_id)
    actor = Actor(
        user_id=user.id,
        username=user.username,
        display_name=user.display_name,
        merchant_id=memberships[0].merchant_id,
        merchant_ref=merchant.merchant_ref if merchant else "",
        role=memberships[0].role,
        session_id=issued.session_id,
    )
    return _identity(actor)


@router.post(
    "/logout",
    status_code=204,
    summary="Sign out",
    description="Revokes the current session immediately and clears both cookies.",
)
def logout(
    request: Request,
    actor: Annotated[Actor, Depends(current_actor)],
    db: DbSession,
) -> Response:
    _sessions_of(request).resolve_and_revoke(db, request.cookies.get(SESSION_COOKIE) or "")
    logger.info("auth.logout", extra={"username": actor.username})
    cleared = Response(status_code=204)
    clear_session_cookie(cleared)
    clear_csrf_cookie(cleared)
    return cleared


@router.get(
    "/me",
    response_model=IdentityResponse,
    summary="Current identity",
    responses={401: {"model": None, "description": "No usable session."}},
)
def me(actor: Annotated[Actor, Depends(current_actor)]) -> IdentityResponse:
    return _identity(actor)
