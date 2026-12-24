"""Machine authentication (B05, STEP 6, M-12).

A service credential is a row, not a token registry: the caller presents
`pps_<credential id>.<secret>`, the id names the row and the secret is compared
against its SHA-256. Nothing reversible is stored.

Two structural guarantees:

* the credential's allowlist is the whole authorization — there is no role, so it
  cannot acquire a capability nobody granted;
* a service principal is a different type from a human `Actor`, so a route that
  needs a human decision cannot even be handed one.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass

from sqlalchemy.orm import Session as OrmSession

from app.api.errors import ApiError
from app.auth.tokens import constant_time_equals, parse_service_token, service_secret_hash
from app.db.models.sources import SourceCredential

#: Scheme keyword for the Authorization header.
SERVICE_SCHEME = "Service"

#: Compared against when the credential id is unknown, to keep timing flat.
_DUMMY_HASH = service_secret_hash("dummy-secret-that-is-never-valid")


@dataclass(frozen=True)
class ServicePrincipal:
    """Who is calling, and exactly what they may do."""

    credential_id: uuid.UUID
    merchant_id: uuid.UUID
    label: str
    kind: str
    source_id: uuid.UUID
    courier_id: uuid.UUID | None
    allowed_operations: frozenset[str]

    def allows(self, operation: str) -> bool:
        return operation in self.allowed_operations


def split_authorization(value: str | None) -> tuple[str, str] | None:
    """Split `Scheme credential` into its parts, or None when absent/malformed."""
    if not value:
        return None
    scheme, _, credential = value.partition(" ")
    if not credential.strip():
        return None
    return scheme.strip(), credential.strip()


def authenticate_service(db: OrmSession, token: str) -> ServicePrincipal:
    """Resolve a service token or raise the matching envelope error."""
    parsed = parse_service_token(token)
    if parsed is None:
        raise ApiError(401, code="SERVICE_UNAUTHENTICATED", message="A valid service credential is required.")

    credential_id, secret = parsed
    presented = service_secret_hash(secret)
    row = db.get(SourceCredential, credential_id)
    stored = row.secret_hash if row is not None else _DUMMY_HASH

    if not constant_time_equals(presented, stored) or row is None:
        raise ApiError(401, code="SERVICE_UNAUTHENTICATED", message="A valid service credential is required.")

    if row.revoked_at is not None:
        raise ApiError(401, code="SERVICE_CREDENTIAL_REVOKED", message="This service credential has been revoked.")

    return ServicePrincipal(
        credential_id=row.id,
        merchant_id=row.merchant_id,
        label=row.label,
        kind=row.kind,
        source_id=row.source_id,
        courier_id=row.courier_id,
        allowed_operations=frozenset(row.allowed_operations),
    )
