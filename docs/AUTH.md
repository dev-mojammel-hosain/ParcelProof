# Authentication and authorization

**Batch:** B05 · **Revision:** `9a1c4f7b2d30` · **Owner:** W01

Who is acting, what they may do, and how the server proves both. This document
describes what is implemented; anything marked *not yet verified* says so.

Specification: PRD §4 (the capability matrix), TDD §5 (review protocol) and §9
(operator and execution security), SAD §1 and §5, findings M-12, M-13, S-12, S-14.

## 1. Two principals, never interchanged

| Principal | Proves itself with | Authorises with | Routes |
|---|---|---|---|
| `Actor` (a person) | `pp_session` cookie holding an opaque token | the PRD capability matrix, from one active role | `/v1/...` |
| `ServicePrincipal` (a machine) | `Authorization: Service pps_<id>.<secret>` | an explicit operation allowlist on the credential row | `/internal/...` |

They are different types with different dependencies, so a service credential can
never satisfy a human route and a browser session can never satisfy an internal
one. Both refusals are tested (`test_service_auth.py`, scenarios 22 and 23).

## 2. Passwords

Argon2id through `argon2-cffi` 25.1.0 (RFC 9106 low-memory parameters, the
library defaults). A stored value is a self-describing `$argon2id$v=19$m=…,t=…,p=…`
string, so verification uses the parameters the hash was created with and a
stronger parameter set can be adopted without a migration: the next successful
login rehashes (`needs_rehash`).

Three properties are enforced rather than assumed:

- **No plaintext** is stored, logged, echoed or returned. `test_auth_login.py`
  asserts the response body, the log record and the database row.
- **No user enumeration.** An unknown username performs one verification against
  a dummy hash, so the timing matches a wrong password, and both answer the same
  `401 INVALID_CREDENTIALS` with identical text.
- **No silent lockout.** A disabled user and an account with no active role get
  exactly the same answer as a wrong password.

## 3. Session lifecycle

| Property | Value | Where |
|---|---|---|
| Token | 32 random bytes, URL-safe; only its SHA-256 is stored | `app/auth/tokens.py` |
| Cookie | `pp_session`, `HttpOnly`, `Secure`, `SameSite=Lax`, `Path=/` | `app/auth/cookies.py` |
| Idle expiry | 30 minutes, sliding, extended on each authenticated request | `sessions.idle_expires_at` |
| Absolute expiry | 8 hours from issue, never extended | `sessions.absolute_expires_at` |
| Rotation | a session presented at login is revoked and replaced | `POST /v1/auth/login` |
| Revocation | `revoked_at`, honoured on the next request | `POST /v1/auth/logout`, operators |

`Secure` is not configurable: B06 terminates TLS on `https://localhost:8443` and
the desk only ever runs on an HTTPS origin. Tests therefore speak HTTPS to the
test client rather than weakening the cookie.

The idle window is a database column, not a client claim, and every authenticated
request reads the row — so revocation, membership withdrawal and deactivation all
take effect on the very next request, with no client-side state involved.

### Login flow

1. `GET /v1/auth/csrf` sets the readable `pp_csrf` cookie and returns the value.
2. `POST /v1/auth/login` with `Origin`, `X-CSRF-Token`, `{username, password}`.
3. The server throttles, verifies, checks the account and its single active
   membership, revokes any session presented, then issues a new one.
4. The response sets both cookies and returns the identity with its capabilities.

### Failure codes

| Situation | Status | Code |
|---|---|---|
| Unknown user, wrong password, disabled account, no active role | 401 | `INVALID_CREDENTIALS` |
| No session cookie | 401 | `UNAUTHENTICATED` |
| Session revoked (logout, rotation, operator action) | 401 | `SESSION_REVOKED` |
| Idle or absolute expiry reached | 401 | `SESSION_EXPIRED` |
| Membership withdrawn while signed in | 403 | `NO_ACTIVE_MEMBERSHIP` |
| Role lacks the capability | 403 | `FORBIDDEN` |
| Reviewer is the draft author | 403 | `SELF_APPROVAL_FORBIDDEN` |
| Origin missing or not allowed | 403 | `ORIGIN_NOT_ALLOWED` |
| CSRF token missing or wrong | 403 | `CSRF_TOKEN_INVALID` |
| Too many recent failures for this identity and address | 429 | `TOO_MANY_ATTEMPTS` |
| Database unreachable | 503 | `DEPENDENCY_UNAVAILABLE` |

Every one of these uses the single error envelope `{code, message, trace_id}`
and carries the same value in `X-Trace-ID`.

Every one of these uses the single error envelope `{code, message, trace_id}`
and carries the same value in `X-Trace-ID`.

## 4. Login throttling

Bounded and process-local (`app/auth/throttle.py`, S-14): five failures inside
300 seconds lock the bucket for 60 seconds, and the caller gets
`429 TOO_MANY_ATTEMPTS` with the remaining seconds. The bucket is keyed by
`username|client address`, so one person's spray cannot lock another out; a
successful login clears it.

The state lives in memory because the sandbox runs a single API process. A
multi-worker deployment would need a shared store, and that is recorded as a
revisit condition in D-047 rather than pretended away.

## 5. CSRF and origin

`BrowserSecurityMiddleware` protects every unsafe method on the browser surface,
so a route added later inherits the protection instead of having to remember it:

1. `Origin` must be present and must match `API_ALLOWED_ORIGINS`
   (`https://localhost:8443`), or the request is refused.
2. `X-CSRF-Token` must equal the `pp_csrf` cookie (double submit, M-13).
3. When a session cookie is present, the token must also equal the value derived
   from that session — `HMAC-SHA256(API_CSRF_SECRET, session token)` — so a token
   minted for another session is useless.

`/internal` and `/health` are exempt: the first is a machine surface, the second
is read-only and unauthenticated. There is **no CORS middleware**: the desk is
same-origin with the gateway, so the API never emits a cross-origin allow header
(asserted in `test_auth_csrf.py`).

Session fixation is prevented twice over: the identifier is rotated at login, and
the CSRF token is derived from the session, so it rotates with it.

## 6. The capability matrix

`app/auth/policy.py` is the single machine-readable copy of PRD §4. Routes call
`require_capability(...)`; nothing else may grant permission. An unknown role has
no capabilities and an unknown capability has no roles — deny by default.

| Capability | Analyst | Reviewer | Lead | Maintainer | Route owner |
|---|---|---|---|---|---|
| `evidence.read` | yes | yes | yes | — | B09+ |
| `evidence.write` | yes | — | yes | — | B09+ |
| `draft.submit` | yes | — | yes | — | B20 |
| `draft.decide` | — | yes | — | — | B21 |
| `history.export` | — | yes | yes | — | B24 |
| `job.inspect` | — | — | yes | yes | B14+ |
| `job.replay` | — | — | yes | yes | B25 |
| `health.read` | yes | yes | yes | yes | B29 |

Notes that the table alone does not convey:

- a **lead may not approve**, even though a lead submits and exports;
- a **maintainer sees health metadata only** — no evidence, no drafts;
- `draft.decide` additionally requires the reviewer to differ from the author,
  which is a check on identity, not on role (`decide_policy_violation`).

Because B09 onwards own the business routes, B05 proves the matrix twice: as a
pure policy test that walks every row, and through **test-only probes** — one per
capability — attached inside the test application and never present in the
OpenAPI document.

Merchant scope comes from the session, never from a body: the membership decides
the merchant, and a user in merchant B asking for merchant A is answered with
merchant B (`test_16_merchant_scope_comes_from_the_session_not_the_body`).

## 7. Service credentials

A credential row binds a merchant, a source and (for a feed) its courier to an
explicit allowlist. The caller presents `pps_<credential id>.<secret>`; the id
names the row and the SHA-256 of the secret is compared in constant time. Nothing
reversible is stored — `secret_hash` is a 64-character hex digest.

| Element | Value |
|---|---|
| Kinds | `source` (a feed; must name its courier) or `automation` (no courier) |
| Allowlist | `allowed_operations text[]`, non-empty, CHECKed against the vocabulary |
| Refused structurally | `draft.decide` and `history.export` can never appear in an allowlist |
| Revocation | `revoked_at` → `401 SERVICE_CREDENTIAL_REVOKED` |
| Rotation | change `SEED_SERVICE_SECRET` and re-run `npm run seed`; the new digest replaces the old |
| Scope denial | `403 SERVICE_SCOPE_DENIED` |

The operation vocabulary lives in `app/auth/policy.py` (`SERVICE_OPERATIONS`):
`source.import`, `imports.chunk`, `delivery.ingest`, `message.ingest`,
`messages.predict`, `messages.resolve`, `messages.route`, `cases.evidence`,
`cases.evaluate`, `cases.publish`, `actions.check`, `actions.commit`,
`actions.lookup`, `jobs.claim`, `jobs.renew`, `jobs.fail`, `jobs.sweep`,
`incidents.report`, `retention.run`, `service.introspect`.

B05 implements **no** operation in that list. Only `service.introspect` has a
route (`GET /internal/whoami`), which returns the caller's own identity and scope
and nothing else. Every other operation is wired by the batch that owns it.

Two guarantees hold because of the schema, not because of code:

- a credential with an empty allowlist cannot be inserted (`scope_not_empty`);
- an allowlist containing a human-only operation cannot be inserted
  (`no_human_only_operations`) — so a credential that could approve a draft

## 8. Provisioning and revocation

### Sandbox identities

`npm run seed` creates one merchant (`M-DESK`), four people with one role each,
a message source with its courier, and one automation credential
(`n8n-workflow`). Every row has a deterministic identifier derived from its name,
so the command is idempotent: a second run reconciles and rewrites nothing.
`--check` reports what exists without writing.

Seeding uses the **application** identity — it needs only SELECT/INSERT/UPDATE —
and refuses anything but `PARCELPROOF_ENV=sandbox` or `test` (S-12).

### Where the passwords live

In the git-ignored `.env`, generated locally by `npm run init-env`. They appear
nowhere else: not in Git, not in the seed output, not in logs, not in the test
reports, not in this document. `npm run doctor` reports whether each is set and
never its value.

| Identity | Role | Environment variable |
|---|---|---|
| `analyst` | Analyst | `SEED_ANALYST_PASSWORD` |
| `reviewer` | Reviewer | `SEED_REVIEWER_PASSWORD` |
| `lead` | Lead | `SEED_LEAD_PASSWORD` |
| `maintainer` | Maintainer | `SEED_MAINTAINER_PASSWORD` |
| `n8n-workflow` (machine) | — | `SEED_SERVICE_SECRET` |

The analyst and the reviewer are deliberately different people: PRD §4 requires
that a reviewer decide another person's draft, and self-approval is refused.

### Signing in locally

```powershell
npm run seed                       # once, and after any .env change
python -m app.tools.auth_smoke     # inside the api image; asserts the guards
```

A browser cannot sign in until B06 publishes the HTTPS gateway: the cookies are
`Secure`, so they are not sent over plain HTTP. That is the requirement, not a
gap — see §9.

The service credential's token is `pps_<credential id>.<SEED_SERVICE_SECRET>`.
`npm run seed -- --check` prints the credential id (not the secret):

```powershell
# inside the api image, on the internal network
python -c "import urllib.request as r; req=r.Request('http://api:8000/internal/whoami', headers={'Authorization': 'Service pps_<id>.<secret>'}); print(r.urlopen(req).read().decode())"
```

### Revoking

| Target | How | Effect |
|---|---|---|
| One session | `POST /v1/auth/logout` | that session only, immediately |
| Every session of a person | `UPDATE app.sessions SET revoked_at = now() WHERE user_id = …` | all sessions, on the next request |
| A person | `UPDATE app.users SET is_active = false …` | login refused, live sessions revoked |
| A role | `UPDATE app.memberships SET is_active = false …` | `403 NO_ACTIVE_MEMBERSHIP` on the next request |
| A machine credential | `UPDATE app.source_credentials SET revoked_at = now() …` | `401 SERVICE_CREDENTIAL_REVOKED` |

None of these needs a restart, and none of them relies on the client forgetting
anything.

## 9. What depends on B06

Verified now, without TLS:

- every rule above, through 89 automated tests over HTTPS against the real
  database, and seven live probes against the running container
  (`app/tools/auth_smoke.py`).

**Not yet verified, and deliberately not claimed:**

- a real browser storing and sending the `Secure` cookies over
  `https://localhost:8443`, and therefore the end-to-end login, logout and
  session-expiry experience in the desk UI;
- the gateway refusing `/internal` from the edge network (B06 §2);
- the login page's own CSRF bootstrap, which belongs to the desk (B18).

B05 also does **not** implement public registration, social sign-in, password
recovery, multi-merchant switching, remember-me or any identity feature outside
PRD §4.

## 10. Acceptance scenarios

All 30 B05 scenarios are covered by named tests; the mapping lives in
`docs/REQUIREMENTS_TRACEABILITY.md` and the evidence file
`evidence/runs/2026-12-24-b05-evidence.md`.

  cannot be created at all, even by a mistake in application code.
