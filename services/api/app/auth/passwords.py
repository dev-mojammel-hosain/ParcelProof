"""Password hashing (B05).

Argon2id through `argon2-cffi`, which is the maintained reference implementation
and the algorithm TDD section 9 asks for. Two properties matter:

* a stored value is a self-describing `$argon2id$v=19$m=…` string, so verification
  uses the parameters the hash was created with — a test may seed a cheap hash and
  production keeps the strong one;
* an unknown username still performs one verification against a dummy hash, so
  response time does not reveal whether the account exists.
"""

from __future__ import annotations

import secrets

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError, VerifyMismatchError

#: RFC 9106 low-memory profile; these are argon2-cffi's documented defaults.
PRODUCTION_HASHER = PasswordHasher()

#: Verified when the username is unknown. Computed once at import.
_DUMMY_HASH = PRODUCTION_HASHER.hash(secrets.token_urlsafe(32))


def hash_password(password: str, hasher: PasswordHasher | None = None) -> str:
    """Hash a password for storage. Never store the input itself."""
    return (hasher or PRODUCTION_HASHER).hash(password)


def verify_password(stored_hash: str | None, password: str) -> bool:
    """True when the password matches the stored hash. Never raises."""
    if not stored_hash:
        return False
    try:
        return PRODUCTION_HASHER.verify(stored_hash, password)
    except (VerifyMismatchError, VerificationError, InvalidHashError):
        return False


def spend_dummy_verification(password: str) -> None:
    """Burn the same work as a real verification, for an unknown username."""
    verify_password(_DUMMY_HASH, password)


def needs_rehash(stored_hash: str) -> bool:
    """True when the stored hash uses weaker parameters than production."""
    try:
        return PRODUCTION_HASHER.check_needs_rehash(stored_hash)
    except InvalidHashError:
        return True


#: A cheap hasher for tests only. Verification still uses the stored parameters,
#: so a seeded cheap hash verifies quickly without touching production settings.
def _test_hasher(time_cost: int = 1, memory_cost: int = 8) -> PasswordHasher:
    return PasswordHasher(time_cost=time_cost, memory_cost=memory_cost, parallelism=1)


TEST_HASHER = _test_hasher()
