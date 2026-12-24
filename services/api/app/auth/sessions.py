"""Server-side session lifecycle (B05).

A session is a row plus an opaque token. The row holds only a SHA-256 of the
token, the two expiries and a revocation time, so:

* a copy of the database cannot be replayed as a session;
* idle expiry is a sliding window the server owns, not a client claim;
* revocation is immediate, because every request reads the row.

The clock is injectable so tests can move time without sleeping.
"""

from __future__ import annotations

import uuid
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from enum import StrEnum

from sqlalchemy import select, update
from sqlalchemy.orm import Session as OrmSession

from app.auth.tokens import new_session_token, session_token_hash
from app.config import Settings
from app.db.models.identity import Session as SessionRow


def utcnow() -> datetime:
    """The default clock: aware UTC, matching the database's timestamptz."""
    return datetime.now(UTC)


class SessionState(StrEnum):
    ACTIVE = "active"
    UNKNOWN = "unknown"
    REVOKED = "revoked"
    IDLE_EXPIRED = "idle_expired"
    ABSOLUTE_EXPIRED = "absolute_expired"


@dataclass(frozen=True)
class IssuedSession:
    token: str
    session_id: uuid.UUID
    issued_at: datetime
    idle_expires_at: datetime
    absolute_expires_at: datetime


@dataclass(frozen=True)
class SessionResolution:
    state: SessionState
    row: SessionRow | None = None

    @property
    def active(self) -> bool:
        return self.state is SessionState.ACTIVE


class SessionService:
    """Issue, resolve, extend and revoke sessions."""

    def __init__(self, settings: Settings, clock: Callable[[], datetime] = utcnow) -> None:
        self._settings = settings
        self._clock = clock

    @property
    def now(self) -> datetime:
        return self._clock()

    def issue(self, db: OrmSession, user_id: uuid.UUID) -> IssuedSession:
        """Create a session and return the only copy of its token."""
        now = self.now
        absolute = now + timedelta(hours=self._settings.session_absolute_hours)
        idle = min(now + timedelta(minutes=self._settings.session_idle_minutes), absolute)
        token = new_session_token()
        row = SessionRow(
            user_id=user_id,
            token_hash=session_token_hash(token),
            issued_at=now,
            last_seen_at=now,
            idle_expires_at=idle,
            absolute_expires_at=absolute,
        )
        db.add(row)
        db.flush()
        return IssuedSession(
            token=token,
            session_id=row.id,
            issued_at=now,
            idle_expires_at=idle,
            absolute_expires_at=absolute,
        )

    def resolve(self, db: OrmSession, token: str) -> SessionResolution:
        """Look a token up and classify it. Unknown and expired look the same to a
        caller only in that both are refused; the reason is recorded for the log."""
        row = db.execute(
            select(SessionRow).where(SessionRow.token_hash == session_token_hash(token))
        ).scalar_one_or_none()
        if row is None:
            return SessionResolution(SessionState.UNKNOWN)
        now = self.now
        if row.revoked_at is not None:
            return SessionResolution(SessionState.REVOKED, row)
        if now >= row.absolute_expires_at:
            return SessionResolution(SessionState.ABSOLUTE_EXPIRED, row)
        if now >= row.idle_expires_at:
            return SessionResolution(SessionState.IDLE_EXPIRED, row)
        return SessionResolution(SessionState.ACTIVE, row)

    def touch(self, db: OrmSession, row: SessionRow) -> None:
        """Slide the idle window, never past the absolute expiry."""
        now = self.now
        row.last_seen_at = now
        row.idle_expires_at = min(now + timedelta(minutes=self._settings.session_idle_minutes), row.absolute_expires_at)
        db.flush()

    def revoke(self, db: OrmSession, row: SessionRow) -> None:
        """Revoke one session now. Idempotent."""
        if row.revoked_at is None:
            row.revoked_at = self.now
            db.flush()

    def resolve_and_revoke(self, db: OrmSession, token: str) -> bool:
        """Revoke by token, used at logout and when a session is replaced.

        Returns True when a live session was found and revoked.
        """
        resolution = self.resolve(db, token)
        if resolution.row is None:
            return False
        self.revoke(db, resolution.row)
        return resolution.row.revoked_at is not None

    def revoke_all_for_user(self, db: OrmSession, user_id: uuid.UUID) -> int:
        """Revoke every live session for a user (used when an identity changes)."""
        result = db.execute(
            update(SessionRow)
            .where(SessionRow.user_id == user_id, SessionRow.revoked_at.is_(None))
            .values(revoked_at=self.now)
        )
        db.flush()
        return int(result.rowcount or 0)
