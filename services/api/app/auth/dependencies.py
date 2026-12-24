"""Reusable authorization dependencies (B05, STEP 4).

Two principal types, deliberately distinct:

* `Actor` — a human with a session, a merchant and exactly one role;
* `ServicePrincipal` — a machine with an allowlist and no role at all.

A route declares which one it accepts by depending on `current_actor` or
`current_service`, so a service credential can never satisfy a human route and a
browser session can never satisfy an internal one. Authorization then reads the
PRD matrix; there is no other source of permission.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from typing import Annotated

from fastapi import Depends, Request
from sqlalchemy import select
from sqlalchemy.orm import Session as OrmSession

from app.api.errors import EXTRA_CODES, ApiError
from app.auth.cookies import SESSION_COOKIE
from app.auth.policy import Capability, capabilities_for
from app.auth.service_auth import SERVICE_SCHEME, ServicePrincipal, authenticate_service, split_authorization
from app.auth.sessions import SessionService, SessionState
from app.config import Settings
from app.db.models.identity import Membership, Merchant, User
from app.db.session import get_db

DbSession = Annotated[OrmSession, Depends(get_db)]

#: Why a session is not usable, mapped to the code the client receives.
_STATE_CODES = {
    SessionState.UNKNOWN: "UNAUTHENTICATED",
    SessionState.REVOKED: "SESSION_REVOKED",
    SessionState.IDLE_EXPIRED: "SESSION_EXPIRED",
    SessionState.ABSOLUTE_EXPIRED: "SESSION_EXPIRED",
}


@dataclass(frozen=True)
class Actor:
    """An authenticated human, bound to one merchant and one role."""

    user_id: uuid.UUID
    username: str
    display_name: str
    merchant_id: uuid.UUID
    merchant_ref: str
    role: str
    session_id: uuid.UUID

    @property
    def capabilities(self) -> frozenset[Capability]:
        return capabilities_for(self.role)

    def can(self, capability: Capability) -> bool:
        return capability in self.capabilities


def named_error(code: str) -> ApiError:
    """Build the envelope error for one of the named codes."""
    entry = EXTRA_CODES[code]
    return ApiError(entry.status, code=entry.spec.code, message=entry.spec.message)


def settings_of(request: Request) -> Settings:
    return request.app.state.settings


def session_service_of(request: Request) -> SessionService:
    return request.app.state.session_service


def client_address(request: Request) -> str:
    """The caller address used for throttling. Never logged."""
    return request.client.host if request.client else "unknown"


def is_service_request(request: Request) -> bool:
    parts = split_authorization(request.headers.get("authorization"))
    return bool(parts and parts[0].lower() == SERVICE_SCHEME.lower())


def current_actor(request: Request, db: DbSession) -> Actor:
    """Resolve the browser session, or refuse.

    Every protected browser route depends on this, so authorization is checked on
    each request: a revoked session, a deactivated user or a removed membership
    takes effect on the very next call, with no client-side state involved.
    """
    if is_service_request(request):
        # A machine credential must never be able to act as a person.
        raise named_error("SERVICE_SCOPE_DENIED")

    token = request.cookies.get(SESSION_COOKIE)
    if not token:
        raise ApiError(401, code="UNAUTHENTICATED", message="Authentication is required.")

    service = session_service_of(request)
    resolution = service.resolve(db, token)
    if not resolution.active or resolution.row is None:
        raise named_error(_STATE_CODES[resolution.state])

    row = resolution.row
    user = db.get(User, row.user_id)
    if user is None or not user.is_active:
        # Deactivating a user invalidates the live session immediately.
        service.revoke(db, row)
        raise named_error("SESSION_REVOKED")

    memberships = (
        db.execute(select(Membership).where(Membership.user_id == user.id, Membership.is_active.is_(True)))
        .scalars()
        .all()
    )
    if len(memberships) != 1:
        # Zero: the role was withdrawn. More than one: the merchant is ambiguous,
        # so fail closed rather than guess.
        raise named_error("NO_ACTIVE_MEMBERSHIP")

    membership = memberships[0]
    merchant = db.get(Merchant, membership.merchant_id)
    if merchant is None:
        raise named_error("NO_ACTIVE_MEMBERSHIP")

    service.touch(db, row)
    return Actor(
        user_id=user.id,
        username=user.username,
        display_name=user.display_name,
        merchant_id=merchant.id,
        merchant_ref=merchant.merchant_ref,
        role=membership.role,
        session_id=row.id,
    )


def require_capability(capability: Capability):
    """Dependency factory: the caller must hold this PRD capability."""

    def dependency(actor: Annotated[Actor, Depends(current_actor)]) -> Actor:
        if not actor.can(capability):
            raise ApiError(403, code="FORBIDDEN", message="This action is not permitted.")
        return actor

    return dependency


def current_service(request: Request, db: DbSession) -> ServicePrincipal:
    """Resolve a machine credential, or refuse.

    A browser session is not accepted here: separation of the two surfaces is the
    point, so a cookie-authenticated request on an internal route is refused.
    """
    if request.cookies.get(SESSION_COOKIE):
        raise ApiError(
            401,
            code="SERVICE_UNAUTHENTICATED",
            message="Service routes do not accept browser sessions.",
        )

    parts = split_authorization(request.headers.get("authorization"))
    if parts is None or parts[0].lower() != SERVICE_SCHEME.lower():
        raise named_error("SERVICE_UNAUTHENTICATED")

    return authenticate_service(db, parts[1])


def require_service(operation: str):
    """Dependency factory: the credential's allowlist must contain the operation."""

    def dependency(principal: Annotated[ServicePrincipal, Depends(current_service)]) -> ServicePrincipal:
        if not principal.allows(operation):
            raise named_error("SERVICE_SCOPE_DENIED")
        return principal

    return dependency
