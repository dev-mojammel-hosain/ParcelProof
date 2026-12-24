"""Login throttling (B05, S-14).

A bounded window of failures per (username, client address) triggers a temporary
lockout. Deliberately small and process-local: the API runs as a single instance
in this sandbox, and a shared store would be a second source of truth for
something that only needs to slow an attacker down.

The window and lockout are configuration, so the tests can drive them with a
controlled clock instead of sleeping.
"""

from __future__ import annotations

import threading
from collections.abc import Callable
from dataclasses import dataclass, field
from time import monotonic

#: Hard cap on tracked keys, so a spray of usernames cannot grow memory unbounded.
MAX_TRACKED_KEYS = 10_000


@dataclass
class _Entry:
    failures: list[float] = field(default_factory=list)
    locked_until: float | None = None


class LoginThrottle:
    """Counts failures and answers "is this caller locked out right now?"."""

    def __init__(
        self,
        max_failures: int,
        window_seconds: int,
        lockout_seconds: int,
        clock: Callable[[], float] = monotonic,
    ) -> None:
        self._max_failures = max_failures
        self._window = window_seconds
        self._lockout = lockout_seconds
        self._clock = clock
        self._entries: dict[str, _Entry] = {}
        self._lock = threading.Lock()

    @staticmethod
    def key(username: str, client: str) -> str:
        """One bucket per credential plus caller, not per username alone.

        Keying on the pair means an attacker cannot lock a real user out without
        also controlling their address.
        """
        return f"{username.strip().lower()}|{client}"

    def remaining_lockout(self, key: str) -> int:
        """Seconds still locked, or 0 when the caller may try."""
        now = self._clock()
        with self._lock:
            entry = self._entries.get(key)
            if entry is None or entry.locked_until is None:
                return 0
            remaining = entry.locked_until - now
            if remaining <= 0:
                entry.locked_until = None
                entry.failures.clear()
                return 0
            return int(remaining) + 1

    def record_failure(self, key: str) -> bool:
        """Record a failure; returns True when this one triggered a lockout."""
        now = self._clock()
        with self._lock:
            if len(self._entries) >= MAX_TRACKED_KEYS and key not in self._entries:
                self._prune(now)
            entry = self._entries.setdefault(key, _Entry())
            entry.failures = [stamp for stamp in entry.failures if now - stamp < self._window]
            entry.failures.append(now)
            if len(entry.failures) >= self._max_failures:
                entry.locked_until = now + self._lockout
                entry.failures.clear()
                return True
            return False

    def clear(self, key: str) -> None:
        """Forget a caller's history after a successful login."""
        with self._lock:
            self._entries.pop(key, None)

    def reset(self) -> None:
        """Drop all state (tests and a deliberate operator reset)."""
        with self._lock:
            self._entries.clear()

    def _prune(self, now: float) -> None:
        """Drop idle buckets so the map stays bounded."""
        stale = [
            key
            for key, entry in self._entries.items()
            if (entry.locked_until is None or entry.locked_until <= now)
            and not any(now - stamp < self._window for stamp in entry.failures)
        ]
        for key in stale:
            del self._entries[key]
        if len(self._entries) >= MAX_TRACKED_KEYS:
            # Still full: drop the oldest half rather than grow without limit.
            for key in list(self._entries)[: MAX_TRACKED_KEYS // 2]:
                del self._entries[key]
