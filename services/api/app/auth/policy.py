"""Authorization policy: the PRD capability matrix (B05).

PRD section 4 states exactly who may do what. This module is the single
machine-readable copy of that table, and everything else calls it, so a route can
never acquire a permission the PRD does not grant.

The default is deny: an unknown role has no capabilities, and an unknown
capability has no roles.
"""

from __future__ import annotations

from enum import StrEnum
from functools import lru_cache


class Role(StrEnum):
    ANALYST = "analyst"
    REVIEWER = "reviewer"
    LEAD = "lead"
    MAINTAINER = "maintainer"


class Capability(StrEnum):
    """One row of the PRD matrix, expressed as what it protects."""

    EVIDENCE_READ = "evidence.read"
    EVIDENCE_WRITE = "evidence.write"
    DRAFT_SUBMIT = "draft.submit"
    DRAFT_DECIDE = "draft.decide"
    HISTORY_EXPORT = "history.export"
    JOB_INSPECT = "job.inspect"
    JOB_REPLAY = "job.replay"
    HEALTH_READ = "health.read"


#: PRD section 4, "Who can do what", transcribed row by row.
ROLE_CAPABILITIES: dict[Role, frozenset[Capability]] = {
    # Read evidence; import, assign, annotate, correct intent; prepare and submit drafts.
    Role.ANALYST: frozenset(
        {
            Capability.EVIDENCE_READ,
            Capability.EVIDENCE_WRITE,
            Capability.DRAFT_SUBMIT,
            Capability.HEALTH_READ,
        }
    ),
    # Read evidence; approve or reject another person's draft; export redacted history.
    # A reviewer may not import, annotate or submit a draft.
    Role.REVIEWER: frozenset(
        {
            Capability.EVIDENCE_READ,
            Capability.DRAFT_DECIDE,
            Capability.HISTORY_EXPORT,
            Capability.HEALTH_READ,
        }
    ),
    # Everything an analyst may do, plus export and controlled replay. A lead still
    # may not approve: only a reviewer decides.
    Role.LEAD: frozenset(
        {
            Capability.EVIDENCE_READ,
            Capability.EVIDENCE_WRITE,
            Capability.DRAFT_SUBMIT,
            Capability.HISTORY_EXPORT,
            Capability.JOB_INSPECT,
            Capability.JOB_REPLAY,
            Capability.HEALTH_READ,
        }
    ),
    # Health metadata and controlled replay only: no evidence, no drafts.
    Role.MAINTAINER: frozenset(
        {
            Capability.JOB_INSPECT,
            Capability.JOB_REPLAY,
            Capability.HEALTH_READ,
        }
    ),
}

#: Operations a machine credential may be scoped to. This is the vocabulary the
#: allowlist column is checked against; none of them is implemented in B05.
SERVICE_OPERATIONS: frozenset[str] = frozenset(
    {
        "source.import",
        "imports.chunk",
        "delivery.ingest",
        "message.ingest",
        "messages.predict",
        "messages.resolve",
        "messages.route",
        "cases.evidence",
        "cases.evaluate",
        "cases.publish",
        "actions.check",
        "actions.commit",
        "actions.lookup",
        "jobs.claim",
        "jobs.renew",
        "jobs.fail",
        "jobs.sweep",
        "incidents.report",
        "retention.run",
        # Introspection only: a credential may ask what it is allowed to do.
        "service.introspect",
    }
)

#: Capabilities that require a human. A service credential can never hold them; a
#: check constraint on the credential table refuses to store them (B05 migration).
HUMAN_ONLY_CAPABILITIES: frozenset[Capability] = frozenset({Capability.DRAFT_DECIDE, Capability.HISTORY_EXPORT})


@lru_cache(maxsize=64)
def capabilities_for(role: str) -> frozenset[Capability]:
    """Capabilities granted to a role. Unknown roles get nothing."""
    try:
        return ROLE_CAPABILITIES[Role(role)]
    except ValueError:
        return frozenset()


def may(role: str, capability: Capability) -> bool:
    """True only when the PRD matrix grants this capability to this role."""
    return capability in capabilities_for(role)


def is_service_operation(operation: str) -> bool:
    """True when the operation is in the documented service vocabulary."""
    return operation in SERVICE_OPERATIONS


def decide_policy_violation(reviewer_user_id, author_user_id) -> str | None:
    """The reason a decision must be refused, or None when it is allowed.

    TDD section 7 requires a reviewer distinct from the draft author. Authoring is
    the analyst's path, deciding is the reviewer's, so this is a check on identity
    rather than on role: the same person may not do both.
    """
    if reviewer_user_id == author_user_id:
        return "SELF_APPROVAL_FORBIDDEN"
    return None
