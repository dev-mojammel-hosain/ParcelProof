"""Internal service surface (B05, TDD section 9).

Reachable only on the private network and only with a service credential. Kept out
of the public OpenAPI document: the desk contract describes the browser API, and
an internal route appearing there would invite a browser client to try it.

`whoami` exists so a workflow can verify its own credential and scope — useful
when wiring B07 and harmless as an attack surface, since it returns only the
caller's own identity.
"""

from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from app.auth.dependencies import require_service
from app.auth.service_auth import ServicePrincipal

router = APIRouter(prefix="/internal", tags=["internal"], include_in_schema=False)

SERVICE_INTROSPECT = "service.introspect"


class ServiceIdentity(BaseModel):
    credential_id: uuid.UUID
    label: str
    kind: str = Field(description="`source` for a feed, `automation` for a workflow.")
    merchant_id: uuid.UUID
    source_id: uuid.UUID
    courier_id: uuid.UUID | None
    allowed_operations: list[str]


@router.get(
    "/whoami",
    response_model=ServiceIdentity,
    summary="Service identity introspection",
    description="Returns the calling credential's identity and its allowed operations.",
)
def whoami(
    principal: Annotated[ServicePrincipal, Depends(require_service(SERVICE_INTROSPECT))],
) -> ServiceIdentity:
    return ServiceIdentity(
        credential_id=principal.credential_id,
        label=principal.label,
        kind=principal.kind,
        merchant_id=principal.merchant_id,
        source_id=principal.source_id,
        courier_id=principal.courier_id,
        allowed_operations=sorted(principal.allowed_operations),
    )
