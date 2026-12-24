# DEVELOPMENT PLAN — ParcelProof

**Phase:** P01 · **Date:** 2026-12-24
**Scope:** the whole V1 baseline (SOW D02–D05, W01–W08) broken into small,
dependency-aware, independently verifiable batches.

---

## How to use this plan

1. Take the lowest-numbered batch whose dependencies are `PASS`.
2. Read its specification references before writing code.
3. Implement, then run the **Verify** commands exactly as written.
4. Record the command, date, revision and observed result in
   `.parcelproof/DEVELOPMENT_LEDGER.md`.
5. Change the status here and in `.parcelproof/PROJECT_STATE.md`.
6. If a batch cannot pass, set it to `BLOCKED` (with a blocker ID) or `FAIL`
   (with the failing command). Never `PASS` without evidence.

**Status values:** `PENDING` · `IN_PROGRESS` · `BLOCKED` · `PASS` · `FAIL`.

### Definition of done for any batch

- The failing test was written first and now passes (TDD §1.4).
- `npm run check` is clean for the touched area.
- No secret, real personal data or identifier appears in code, logs, fixtures
  or exports.
- The batch's **Evidence** line is satisfied and the ledger is updated.
- Every new architectural choice is in `DECISIONS.md`.
- No specification file was modified.

### Planned task-runner commands

These are created by B01 and filled in by the batch that owns them. Nothing in
this table works before its batch lands.

| Command | Batch | Purpose |
|---|---|---|
| `npm run doctor [-- --json]` | B01 | Environment and port report, no secrets |
| `npm run up` / `npm run down` | B02 | Start/stop the `parcelproof` project only |
| `npm run migrate` | B04 | Apply Alembic migrations |
| `npm run seed` | B05 | Load the fictional merchant and demo identities |
| `npm run fixtures` | B08 | Rebuild deterministic fixture files |
| `npm run workflows` | B14 | Validate/import sanitized n8n exports |
| `npm run check [-- <path>]` | B03 | Lint, typecheck, contract diff, tests |
| `npm run e2e` | B18 | Playwright browser tests |
| `npm run replay -- …` | B25 | Paired replay of two bundles |
| `npm run perf -- …` | B27 | Performance workloads |
| `npm run scan` | B28 | Secret and marker scan |
| `npm run heartbeat` | B29 | Scheduler-liveness probe |
| `npm run demo [-- …]` | B30 | Reference walkthrough driver |
| `npm run backup` / `npm run restore-check` | B30 | Backup and isolated restore |

### Dependency map

```
B00
 └─ B01 ─ B02 ─ B03 ─ B04 ─ B05
             │      │      └─ B08 ─ B09 ─ B10 ─ B11 ─ B12 ─ B13
             │      └─ B06 ─ B07 ─────────────┐                │
             └─────────────────────────────────┴─ B14 ──────────┤
                                                   │            │
                        B11 ─ B15 ─ B16 ─ B17 ────┘            │
                        B18 ─ B19 ─ B20 ─ B21 ──────────────── B22 ─ B23 ─ B24
                                                                  │
                                         B25 ─ B26 ─ B27 ─ B28 ─ B29 ─ B30
```

### Work package mapping

| SOW WP | Batches | Acceptance tests |
|---|---|---|
| W01 · Foundation | B01–B08 | enablers for all |
| W02 · Intake | B09, B10, B11, B14 | T01, T02, T03 |
| W03 · Calculation | B12, B13 | T04, T05 |
| W04 · Language | B15, B16, B17 | T06, T16 |
| W05 · Operator desk | B18–B21 | T07, T08, T09 |
| W06 · Recovery | B22–B24 | T10, T11, T12 |
| W07 · Verification | B25–B29 | T13, T14, T15, T17 |
| W08 · Handover | B30 | T18 |

Milestones from SOW §3: **M1** = B14; **M2** = B21; **M3** = B29; **M4** = B30.

---

## Batch B00 · Project initialization and readiness audit

- **WP:** P01 · **Tests:** — · **Status:** **PASS** (evidence E-001)
- **Objective:** freeze the baseline, audit the host, record decisions and
  blockers, and produce this plan.
- **Depends on:** —
- **Spec:** all four documents; SOW D01.
- **Files:** `AGENTS.md`, `README.md`, `.gitignore`, `.gitattributes`,
  `.parcelproof/*`, `docs/*`.
- **Verification:** files exist; `git log` shows the baseline commit; no
  specification file modified.
- **Rollback:** not applicable — the baseline is additive.

---

## Batch B01 · Task runner, `doctor` and repository skeleton

- **WP:** W01 · **Tests:** — · **Status:** **PASS** (evidence E-002, 2026-12-24)
- **Objective:** one cross-platform entry point and an honest environment report.
- **Depends on:** B00.
- **Spec:** TDD §1.3; SOW W01; AGENTS §5; D-007.
- **Files:** `package.json`, `scripts/task.mjs`, `scripts/tasks/doctor.mjs`,
  `.editorconfig`, `.env.example`.
- **Tasks:**
  1. Implement `scripts/task.mjs` as a dispatcher; every task except `doctor`
     exits with code 2 and a "not implemented until Bxx" message.
  2. `doctor` reports OS, Node, npm, Git, Docker, Compose, WSL, per-drive free
     space, availability of ports 8443/5678/5432, and a read-only list of
     foreign containers. Never print environment values, only presence.
  3. `doctor` exits non-zero when a required tool is missing, a required port is
     occupied, or free space on the Docker drive is below 10 GB.
  4. Write `.env.example` with a placeholder for every variable the stack will
     need, grouped by service.
- **Acceptance:** `npm run doctor` exits 0 on this host; the JSON form is stable;
  an unknown task exits 2 with usage; no secret value appears in output.
- **Verify:** `npm run doctor` and `npm run doctor -- --json`.
- **Evidence:** the JSON report saved under `evidence/runs/`, plus the exit code.
- **Rollback:** delete the new files; revert the commit. No state changes.

---

## Batch B02 · Compose topology, PostgreSQL 18.7 and five identities

- **WP:** W01 · **Tests:** — · **Status:** **PASS** (evidence E-003, 2026-12-24; BLK-001 cleared for B02 under D-030)
- **Objective:** an isolated, pinned database with least-privilege roles.
- **Depends on:** B01; BLK-001 cleared.
- **Spec:** SAD §2; TDD §3; D-003, D-009, D-012.
- **Files:** `infra/compose/compose.yaml`, `infra/postgres/init/01-roles.sql`,
  `infra/postgres/init/02-databases.sql`, `scripts/tasks/up.mjs`,
  `scripts/tasks/down.mjs`.
- **Tasks:**
  1. Compose project `parcelproof`; networks `parcelproof_edge` (default) and
     `parcelproof_internal` (`internal: true`); volume `parcelproof_pgdata`.
  2. `postgres:18.7` by digest, memory limit, healthcheck, no published port
     (a dev override may publish `127.0.0.1:5433` only).
  3. Init scripts create `parcelproof_owner`, `parcelproof_migrator`,
     `parcelproof_app`, `parcelproof_maint`, `n8n_owner`; databases
     `parcelproof` and `n8n`; grants per D-012; no superuser.
  4. `up`/`down` refuse to run if the compose project resolves to anything
     other than `parcelproof`.
- **Acceptance:** postgres healthy; both databases exist with distinct owners;
  `parcelproof_app` cannot create a table and cannot delete from `audit`;
  container list before/after shows FlowForge untouched.
- **Verify:** `npm run up`, `npm run doctor -- --db`,
  `docker compose -p parcelproof ps`.
- **Evidence:** `\du` and `\l` output with passwords absent; container diff.
- **Rollback:** `npm run down` (never `-v` unless the volume is provably
  ParcelProof's); revert the commit.

---

## Batch B03 · API skeleton, health, error envelope, OpenAPI export

- **WP:** W01 · **Tests:** — · **Status:** **PASS** (E-005, 2026-12-24)
- **Objective:** a running service with a stable contract surface.
- **Depends on:** B02.
- **Spec:** TDD §1.2, §5, §9; SAD §2; D-020; M-20.
- **Files:** `services/api/pyproject.toml`, `services/api/app/main.py`,
  `app/config.py`, `app/api/health.py`, `app/api/errors.py`,
  `app/observability/trace.py`, `contracts/openapi.json`,
  `contracts/reason-codes.json`, `infra/api/Dockerfile`.
- **Tasks:**
  1. App factory, settings validation, structured logging with trace IDs.
  2. `/health/live` and `/health/ready` (ready fails when the database is
     unreachable or the schema revision is behind).
  3. Error envelope `{code, message, trace_id}`; map 401/403/404/409/410/413/422.
  4. Export the OpenAPI document and the reason-code contract; the `check` task
     diffs both and fails on drift.
- **Acceptance:** live 200; ready 200 with the database and 503 without; unknown
  route returns the envelope; export is reproducible; ruff clean.
- **Verify:** `npm run check -- services/api/tests/test_health.py`,
  `npm run check -- --contract`.
- **Evidence:** pytest output, contract diff (empty), one sample error body.
- **Rollback:** revert the commit; no schema is created in this batch.

---

## Batch B04 · Data model, migrations, invariants and indexes

- **WP:** W01 · **Tests:** supports T17 · **Status:** **PASS** (E-006, 2026-12-24)
- **Objective:** every table, constraint and index the later batches rely on.
- **Depends on:** B03.
- **Spec:** TDD §3, §4, §7; D-012 … D-017; M-04, M-07.
- **Files:** `services/api/app/db/base.py`, `app/db/models/*.py`,
  `alembic/env.py`, `alembic/versions/0001_initial.py`,
  `services/api/tests/test_schema_invariants.py`.
- **Tasks:**
  1. Implement the twelve relation groups of TDD §3 plus the omitted tables
     named in M-04 (`merchants`, `users`, `sources`, `source_credentials`,
     `parcels`, `actions`, `incidents`, `model_registry`, `retention_runs`).
  2. Compound foreign keys inside merchant scope; unique parcel identity
     `(merchant_id, courier_id, parcel_ref)`.
  3. Partial unique index for one active draft per case; unique receipt per
     action and per case revision for the inquiry type; unique
     `(actor, operation, idempotency_key)` on `commands`.
  4. Check constraints: non-negative money ≤ 1,000,000,000 minor units;
     agreement `start < end`; version ≥ 1; state enumerations.
  5. `cases.first_divergence_at` (M-07) and `import_rows.parcel_ref` (M-15).
  6. Grants so `parcelproof_app` cannot delete `audit`, `source_events` or
     `receipts`.
- **Acceptance:** `alembic upgrade head` on an empty database succeeds and
  downgrades cleanly; each invariant has a failing-insert test; the app role is
  denied on the immutable tables.
- **Verify:** `npm run migrate`,
  `npm run check -- services/api/tests/test_schema_invariants.py`.
- **Evidence:** `alembic history`, `\d+` of `cases`, `drafts`, `receipts`,
  `jobs`, plus the test output.
- **Rollback:** `alembic downgrade base` on a sandbox database, then revert.

---

## Batch B05 · Sessions, roles, CSRF, seeded identities, service scopes

- **WP:** W01 · **Tests:** part of T17 · **Status:** PASS (E-007)
- **Objective:** prove who is acting and what they may do, on the server.
- **Depends on:** B04.
- **Spec:** PRD §4; TDD §9; SAD §1, §5; D-012; C-05; M-12, M-13; S-12, S-14.
- **Files (as built):** `services/api/app/auth/*` (`passwords`, `tokens`,
  `sessions`, `throttle`, `cookies`, `middleware`, `policy`, `service_auth`,
  `dependencies`, `router`), `services/api/app/api/internal.py`,
  `services/api/app/db/session.py`, `services/api/app/tools/seed.py`,
  `services/api/app/tools/auth_smoke.py`, `scripts/tasks/seed.mjs`,
  `services/api/alembic/versions/9a1c4f7b2d30_service_scopes.py`,
  `services/api/tests/{auth_support,test_auth_login,test_auth_session,test_auth_csrf,test_auth_throttle,test_authz_matrix,test_service_auth,test_seed}.py`,
  `tests/b05/seed-task.test.mjs`, `docs/AUTH.md`.
  The matrix lives in `app/auth/policy.py` rather than a separate `app/rbac/`
  package: one file, one copy of PRD §4 (D-048).
- **Tasks:**
  1. Password hashing through a maintained library, never hand-rolled.
  2. Opaque server sessions: Secure, HttpOnly, SameSite, rotated at login;
     30-minute idle and 8-hour absolute expiry; logout revokes.
  3. Login throttling with a bounded window; failures logged without the secret.
  4. Origin check plus double-submit CSRF token on every browser mutation.
  5. Encode the **PRD §4 capability matrix** exactly (C-05), table-driven.
  6. Service credentials with an explicit allowed-operation list; a service
     token can never approve a draft or impersonate a reviewer.
  7. Seed one fictional merchant and four sandbox identities (analyst,
     reviewer, lead, maintainer); refuse to seed a non-sandbox environment.
- **Acceptance:** the matrix test walks every row of PRD §4; self-review is
  refused; a service token is refused on `/decision`; expiry boundaries exact;
  a mutation without the CSRF token is refused.
- **Verify:** `npm run seed`,
  `npm run check -- services/api/tests/test_auth_login.py services/api/tests/test_auth_session.py services/api/tests/test_auth_csrf.py services/api/tests/test_auth_throttle.py services/api/tests/test_authz_matrix.py services/api/tests/test_service_auth.py services/api/tests/test_seed.py`,
  `npm run test:b05`.
- **Evidence:** E-007 — pytest output (89 B05 tests), the seeded identity
  inventory, the live smoke run, and the privilege/constraint assertions.
- **Rollback:** revert; seeding is idempotent and sandbox-guarded. The migration
  downgrades cleanly (exercised in B05: `downgrade bcf44cc3e960` then `upgrade`).

---

## Batch B06 · Gateway, local TLS and single origin

- **WP:** W01 · **Tests:** — · **Status:** PENDING (blocked by BLK-003)
- **Objective:** one trusted origin on loopback port 8443.
- **Depends on:** B02, B03; BLK-003 decided.
- **Spec:** SAD §2; PRD §5; D-008.
- **Files:** `infra/gateway/Caddyfile`, `infra/compose/compose.yaml` (gateway),
  `scripts/tasks/tls.mjs`, `docs/runbooks/tls-trust.md`.
- **Tasks:**
  1. Caddy 2.11.9-alpine with an internal CA; publish `127.0.0.1:8443` only.
  2. Route `/` to the built desk, `/v1` to the API, and refuse `/internal` from
     the edge network.
  3. Export the root certificate for the host trust store; document the
     administrator step.
  4. Add HSTS, a restrictive CSP and `X-Content-Type-Options` at the gateway.
- **Acceptance:** `https://localhost:8443/v1/health/live` returns 200; `/internal`
  returns 404 from the edge; no certificate or key file is committed.
- **Verify:** `npm run up`, `npm run check -- --tls`, `curl -sSI https://localhost:8443/v1/health/live`.
- **Evidence:** certificate subject/issuer, response headers, the 404 body.
- **Rollback:** revert; remove only the ParcelProof Caddy volume.

---

## Batch B07 · n8n 3.7.6 with external runners, hardening and egress probe

- **WP:** W01 · **Tests:** part of T17 · **Status:** PENDING (blocked by BLK-005)
- **Objective:** a hardened automation host that cannot reach the internet.
- **Depends on:** B02, B06; BLK-005 accepted.
- **Spec:** SAD §2; TDD §6, §9, §10; D-002, D-010, D-011; S-15; N-01 … N-15.
- **Files:** `infra/compose/compose.yaml` (n8n, n8n-runners),
  `infra/n8n/n8n.env.example`, `scripts/tasks/probe-egress.mjs`,
  `docs/runbooks/n8n-bindings.md`.
- **Tasks:**
  1. `n8nio/n8n:3.7.6` by digest on the internal network, PostgreSQL backend in
     the `n8n` database, encryption key from `.env`, `GENERIC_TIMEZONE=Asia/Dhaka`.
  2. Execution data saving disabled, pruning on, binary data on filesystem,
     `N8N_SECURE_COOKIE=false` for the loopback editor.
  3. `n8nio/runners:3.7.6` with `N8N_RUNNERS_MODE=external` and a generated
     `N8N_RUNNERS_AUTH_TOKEN`.
  4. SSRF protection on with `N8N_SSRF_ALLOWED_HOSTNAMES=api`; verify n8n can
     reach the API and cannot reach an unlisted internal host.
  5. Editor published on `127.0.0.1:5678` only, with basic auth.
  6. An egress probe from the internal network must fail; the probe is a test.
- **Acceptance:** n8n healthy; editor reachable on loopback only; probe denied;
  a test workflow run leaves zero execution rows.
- **Verify:** `npm run up`, `npm run probe-egress`,
  `curl -I http://127.0.0.1:5678`.
- **Evidence:** probe output, n8n version, settings dump with secrets redacted,
  execution count.
- **Rollback:** `docker compose -p parcelproof stop n8n n8n-runners`; revert.

---

## Batch B08 · Fixture builder and dataset manifest

- **WP:** W01 · **Tests:** inputs for T01–T12 · **Status:** PENDING
- **Objective:** one deterministic, fictional dataset that every later test uses.
- **Depends on:** B04.
- **Spec:** PRD §2, §4; TDD §2, §4, §8; SOW W01.
- **Files:** `tests/fixtures/orders/*.csv`, `tests/fixtures/payouts/*.csv`,
  `tests/fixtures/deliveries/*.json`, `tests/fixtures/messages/*.json`,
  `tests/fixtures/manifest.json`, `scripts/fixtures/build.py`.
- **Tasks:**
  1. Reference case: `O-1042`, `P-1042`, `B-40`, total 150000; delivery `d1`
     partial approved 90000; payouts `s1` provisional, `s2` final 73000, `s3`
     final 83000; messages in Bangla, Banglish, English and mixed.
  2. Scenario B: the same parcel under an INVOICED agreement of 7000.
  3. Edge fixtures: missing order, two order refs, two line refs, shared line
     ref across parcels, conflicting event id, overpayment 85000, denied
     partial, pending approval, return, non-BDT row, malformed header,
     formula-like identifier, 5,001 rows, over-size file.
  4. The manifest records each file, its purpose, its digest and the expected
     outcome.
- **Acceptance:** rebuilding twice yields identical digests; the manifest covers
  every file; no real personal data.
- **Verify:** `npm run fixtures`,
  `npm run check -- services/api/tests/test_fixture_manifest.py`.
- **Evidence:** manifest with digests, fixture inventory.
- **Rollback:** regenerate; fixtures are inputs only.

---

## Batch B09 · Import staging, CSV validation, row outcomes and resume

- **WP:** W02 · **Tests:** T01 · **Status:** PENDING
- **Objective:** accept order and payout files safely and report every row.
- **Depends on:** B04, B05, B08.
- **Spec:** PRD R01; TDD §2, §5, §7, §11 T01; D-015; M-15.
- **Files:** `services/api/app/api/imports.py`, `app/imports/parser.py`,
  `app/imports/service.py`, `services/api/tests/test_imports.py`.
- **Tasks:**
  1. `POST /imports` multipart with `kind` of `order` or `payout`; 202 only after
     the file is durably staged; 413 over 5 MiB; reject over 5,000 data rows.
  2. Strict CSV: UTF-8 with optional BOM, comma, one header row, quoted fields,
     LF or CRLF; reject bad encoding, duplicate or unexpected columns, malformed
     quoting, formula-like identifiers, non-ASCII or signed money.
  3. Per-row outcomes: accepted, duplicate, historical, conflicting, invalid —
     with a row number and a reason code, never echoing the input value.
  4. `import_rows.parcel_ref` populated at staging; a failed file never reports
     complete; resume cursor advances only on committed chunks.
- **Acceptance:** T01 passes: re-import is idempotent, bad headers rejected
  before any business row, counts reconcile after a simulated crash.
- **Verify:** `npm run check -- services/api/tests/test_imports.py`.
- **Evidence:** pytest output and one import summary JSON with counts.
- **Rollback:** revert; staging tables are additive.

---

## Batch B10 · Source events, heads, conflicts and idempotent deliveries

- **WP:** W02 · **Tests:** T02 · **Status:** PENDING
- **Objective:** one trusted record per slot, with conflicts made visible.
- **Depends on:** B09.
- **Spec:** PRD R02; TDD §3, §4, §5, §11 T02; D-014.
- **Files:** `app/events/service.py`, `app/api/deliveries.py`,
  `services/api/tests/test_events.py`.
- **Tasks:**
  1. `source_events` unique on `(merchant, source, external_id)`; semantic key,
     payload digest excluding transport fields, origin, observed and received
     times.
  2. Heads and conflicts per slot (D-014): lower version is historical; equal
     version and equal facts is a duplicate even under another id; equal version
     with different facts is a conflict; higher trusted version replaces the head.
  3. `POST /deliveries`: kinds full/partial/return; `partial_approved` true,
     false or null; only the delivery credential may assert collection; amount
     rules per TDD §2.
- **Acceptance:** T02 passes; an identical replay changes no business state; a
  conflict blocks the affected parcel and is listed.
- **Verify:** `npm run check -- services/api/tests/test_events.py`.
- **Evidence:** pytest output and an event timeline JSON.
- **Rollback:** revert; event tables are additive.

---

## Batch B11 · Matching, case creation and unmatched search

- **WP:** W02 · **Tests:** T03 · **Status:** PENDING
- **Objective:** link records to one parcel without guessing.
- **Depends on:** B10.
- **Spec:** PRD R03; TDD §3, §4, §5; D-015, D-016, D-024.
- **Files:** `app/matching/service.py`, `app/api/cases.py` (list/get shell),
  `app/api/unmatched.py`, `services/api/tests/test_matching.py`.
- **Tasks:**
  1. Parcel identity `(merchant, courier, parcel_ref)` with one stable case id.
  2. Create the case lazily and only from a verified association.
  3. Apply the ambiguity rules of D-016 with named reason codes.
  4. `GET /unmatched` for orders, payouts and deliveries without a case;
     `GET /cases` and `GET /cases/{id}` with cursor pagination and filters.
  5. Out-of-scope objects return 404, never 403.
- **Acceptance:** T03 passes: missing order, ambiguous order, ambiguous
  allocation and a valid association each behave as specified; nothing is linked
  by fuzzy name, phone suffix or amount.
- **Verify:** `npm run check -- services/api/tests/test_matching.py`.
- **Evidence:** pytest output and one unmatched listing.
- **Rollback:** revert.

---

## Batch B12 · Agreements and the deterministic reconciliation function

- **WP:** W03 · **Tests:** T04 · **Status:** PENDING
- **Objective:** one pure function that turns verified facts into a result.
- **Depends on:** B11.
- **Spec:** PRD R04, §2; TDD §4, §11 T04; C-10, C-11.
- **Files:** `app/domain/reconcile.py`, `app/domain/agreements.py`,
  `app/api/agreements.py`, `services/api/tests/test_reconcile.py`.
- **Tasks:**
  1. Implement the rule order of TDD §4 exactly, as a pure function with no I/O.
  2. Agreement selection: `start <= delivered_at < end`, exclusive end; reject
     invalid intervals; block on zero or more than one match, naming the count
     and the mode (C-10).
  3. `deduction = fee if NET else 0`; reject unknown modes and a net deduction
     above the collection.
  4. Return `WAITING`, `BLOCKED`, `MATCHED` or `REVIEW` plus reason codes.
- **Acceptance:** every branch has a test; the four reference values hold
  (73000 → +10000, 83000 → 0, 85000 → −2000, INVOICED 73000 → +17000); no float
  appears anywhere; permuting the input order yields the same result.
- **Verify:** `npm run check -- services/api/tests/test_reconcile.py`.
- **Evidence:** branch-coverage table and pytest output.
- **Rollback:** revert; the function is pure.

---

## Batch B13 · Revision policy, invalidation and guarded decisions

- **WP:** W03 · **Tests:** T05 · **Status:** PENDING
- **Objective:** make a stale action impossible, and prove it.
- **Depends on:** B04, B12.
- **Spec:** PRD R05; TDD §7, §11 T05; SAD §3, §4; C-07, C-09.
- **Files:** `app/domain/revisions.py`, `app/services/invalidation.py`,
  `app/api/drafts.py` (guards), `services/api/tests/test_revisions.py`,
  `test_stale_actions.py`.
- **Tasks:**
  1. Lock the parcel first, then children in the order case → draft → decision
     → job → receipt.
  2. A material change sets the `UPDATING` flag (C-07), increments the revision,
     invalidates drafts and unsent actions, writes audit and enqueues
     `calc/{case}/{revision}` in the same commit.
  3. Store one immutable calculation per case revision.
  4. Decision path checks revision, expiry, distinct reviewer and pending state;
     a stale rejection is recorded in a transaction that survives the rejection.
- **Acceptance:** T05 passes: a corrected submitted dispute leaves both
  calculations in history; a stale approval returns 409, writes an audit row and
  creates no receipt (no dispatch exists yet, per C-09).
- **Verify:** `npm run check -- services/api/tests/test_revisions.py services/api/tests/test_stale_actions.py`.
- **Evidence:** pytest output, audit rows, case history JSON.
- **Rollback:** revert; revisions are additive to the event log.

---

## Batch B14 · WF01, WF02 and the internal job endpoints

- **WP:** W02 · **Tests:** T01–T03 end to end · **Status:** PENDING
- **Objective:** n8n drives intake and reconciliation through the API only.
- **Depends on:** B07, B13.
- **Spec:** TDD §6 (WF01, WF02), §7, §9; SAD §3; D-002, D-011, D-023.
- **Files:** `services/api/app/api/internal/*.py`,
  `automation/n8n/wf01-intake.json`, `wf02-import-reconcile.json`,
  `automation/n8n/bindings.json`, `scripts/tasks/workflows.mjs`,
  `services/api/tests/test_internal_jobs.py`,
  `tests/e2e/test_intake_flow.py`.
- **Tasks:**
  1. `/internal/jobs/claim`, `/jobs/renew`, `/imports/chunk`,
     `/cases/evidence`, `/cases/evaluate`, `/cases/publish`, `/jobs/fail`.
  2. Claim with `SKIP LOCKED`, lease token 60 s, claim transaction ends before
     business locks; every operation checks token, lease, merchant, kind and
     revision.
  3. WF01: header-auth webhook → validate job id → claim → switch on kind →
     execute sub-workflow; no claim is a safe no-op.
  4. WF02: chunk imports or fetch evidence → validate references → call rules →
     publish only for the current revision.
  5. Notify after commit; a failed notification leaves the job pending.
  6. `npm run workflows` imports children first and rewrites child ids from the
     binding manifest (D-023).
- **Acceptance:** an order, a payout and a delivery produce a published
  calculation end to end; a duplicate wake-up is a no-op; a lost webhook leaves
  pending work; no money value is accepted from n8n.
- **Verify:** `npm run workflows`, `npm run up`,
  `npm run check -- services/api/tests/test_internal_jobs.py`,
  `npm run e2e -- tests/e2e/test_intake_flow.py`.
- **Evidence:** workflow ids, job timeline, published calculation, import counts.
- **Rollback:** unpublish WF01 and WF02 with the n8n CLI, then revert.

---

## Batch B15 · Message intake, normalization, inference service and fallback

- **WP:** W04 · **Tests:** part of T06 · **Status:** PENDING
- **Objective:** accept messages and produce a suggestion that can never move money.
- **Depends on:** B11.
- **Spec:** PRD R06; TDD §8, §9; SAD §1, §5; D-018; S-05.
- **Files:** `app/api/messages.py`, `app/messages/normalize.py`,
  `app/inference/service.py`, `app/inference/registry.py`, `ml/pipeline.py`,
  `services/api/tests/test_messages.py`.
- **Tasks:**
  1. `POST /messages` with an event id; associate only when the order's buyer
     reference matches and exactly one order is possible.
  2. Normalize Unicode and map Bengali digits to ASCII in a derived copy while
     preserving the original.
  3. Extract an amount only from one unambiguous currency expression; reject
     ranges and multiple candidates.
  4. Timeout, missing model or invalid output routes to manual triage.
  5. The model reads prepared text only; it has no database, network, approval
     or payment access. Record `model_id` and scores.
- **Acceptance:** mismatch or ambiguity leaves the message unlinked; ambiguous
  amounts set `needs_review`; an offline model produces a manual task; no model
  output can change money or identity.
- **Verify:** `npm run check -- services/api/tests/test_messages.py`.
- **Evidence:** pytest output and sample predictions with `model_id`.
- **Rollback:** revert; `MODEL_SUGGESTIONS_ENABLED` stays false.

---

## Batch B16 · Dataset protocol, baselines and the locked evaluation report

- **WP:** W04 · **Tests:** T06, T16 · **Status:** PENDING (blocked by BLK-002)
- **Objective:** an honest measurement of the classifier against keywords.
- **Depends on:** B15; BLK-002 cleared.
- **Spec:** PRD R06, N04; TDD §8.2–§8.4, §11 T06 and T16; D-018.
- **Files:** `ml/dataset/{train,validation,test}.jsonl`,
  `ml/dataset/manifest.json`, `ml/train.py`, `ml/evaluate.py`,
  `ml/reports/*.json`, `tests/test_ml_eval.py`.
- **Tasks:**
  1. Label one primary intent per message with the precedence in TDD §8.1;
     record secondary issues as annotations.
  2. Build 120 independently written held-out examples: 30 per writing style,
     six per class per style; keep the same author template, parcel,
     paraphrase or transliteration in one partition.
  3. Compare keyword rules with character 3–5 gram TF-IDF plus logistic
     regression; decide thresholds on validation only.
  4. Report macro-F1, payment-dispute recall, per-style confusion matrices,
     amount and id extraction accuracy, abstention rate, latency and sample
     size. Count abstentions as misses for recall.
- **Acceptance:** the report contains every metric; if either target (0.80
  macro-F1, 0.90 dispute recall) is missed, suggestions stay off and the miss is
  published.
- **Verify:** `python -m ml.evaluate`, `npm run check -- tests/test_ml_eval.py`.
- **Evidence:** `ml/reports/*.json` and the dataset manifest digest.
- **Rollback:** revert; the dataset is additive.

---

## Batch B17 · WF03 message triage, manual queue and analyst correction

- **WP:** W04 · **Tests:** T06 · **Status:** PENDING
- **Objective:** a suggestion or a manual task, never an action.
- **Depends on:** B14, B15, B16.
- **Spec:** PRD R06, §4; TDD §6 (WF03), §5 `/messages/{id}/review`.
- **Files:** `automation/n8n/wf03-message-triage.json`,
  `app/api/internal/messages.py`, `app/api/messages_review.py`,
  `services/api/tests/test_message_routing.py`.
- **Tasks:**
  1. WF03: resolve association → run prediction → IF confidence and schema pass
     → save suggestion, else route to the manual queue.
  2. No branch may assert collection, approve an action or write money.
  3. `POST /messages/{id}/review` saves a corrected label, the verified order
     association and a reason; analyst or lead only.
  4. `GET /messages?linked=false` lists unlinked messages (D-024).
- **Acceptance:** a low-confidence message lands in the manual queue; a model
  error produces a visible task; a correction persists with its reason; no
  monetary state changes on any path.
- **Verify:** `npm run workflows`,
  `npm run check -- services/api/tests/test_message_routing.py`.
- **Evidence:** routing table and correction audit rows.
- **Rollback:** unpublish WF03; revert.

---

## Batch B18 · Desk shell, queue, filters, ageing and stale indicator

- **WP:** W05 · **Tests:** T07 · **Status:** PENDING
- **Objective:** the operator's first screen, usable by keyboard at 390 px.
- **Depends on:** B05, B06, B17.
- **Spec:** PRD R07, §5; TDD §5, §10; D-025; C-07.
- **Files:** `apps/desk/**` (Vite + React + TypeScript scaffold, pinned),
  `apps/desk/src/routes/queue/*`, `apps/desk/tests/*.test.tsx`,
  `tests/e2e/test_queue.py`.
- **Tasks:**
  1. Scaffold with the pinned versions (React 19.3.1, Vite 8.4.6, TypeScript
     5.9.3, Vitest 5.1.2) and self-hosted fonts (D-019).
  2. Shell shows merchant, **Sandbox**, last successful refresh and a stale
     warning when refresh fails; poll active cases every 5 s.
  3. Queue filters: state, owner, blocked reason, date, exact consignment search;
     oldest first by default; filters survive navigation; reset offered.
  4. Show urgency with its reason text (D-025); show `UPDATING` distinctly.
  5. Distinguish "no exceptions" from "failed fetch"; keyboard navigation with
     visible focus; reduced motion respected; 390 px layout.
- **Acceptance:** T07 passes: filters, ageing, keyboard navigation, narrow
  screen and stale-refresh warning all verified.
- **Verify:** `npm run check -- apps/desk`,
  `npm run e2e -- tests/e2e/test_queue.py`.
- **Evidence:** screenshots at 390 px and wide, accessibility check output,
  keyboard transcript.
- **Rollback:** revert; the desk is a static build.

---

## Batch B19 · Case detail, citations and revision highlight

- **WP:** W05 · **Tests:** T07 · **Status:** PENDING
- **Objective:** every number on screen can be traced to a revision.
- **Depends on:** B18.
- **Spec:** PRD R07, §5; TDD §5.
- **Files:** `apps/desk/src/routes/case/*`, `apps/desk/tests/case.test.tsx`,
  `tests/e2e/test_case_detail.py`.
- **Tasks:**
  1. Show verified collection, deduction, expected, reported and the signed
     difference; distinguish shortfall from overpayment in words.
  2. Selecting a value reveals its source revision and event reference.
  3. Render unknown values as "Awaiting evidence"; never as zero.
  4. Highlight the changed field when a new revision arrives; respect reduced
     motion.
  5. At 390 px, place the difference and the blocking reason above the timeline.
- **Acceptance:** every displayed amount resolves to a citation; unknown values
  are labelled; the highlight appears once per change.
- **Verify:** `npm run e2e -- tests/e2e/test_case_detail.py`.
- **Evidence:** screenshots and DOM assertions.
- **Rollback:** revert.

---

## Batch B20 · Drafts: template, freeze, citations and replacement

- **WP:** W05 · **Tests:** T08 · **Status:** PENDING
- **Objective:** the analyst can prepare a supported query, and an edit cannot
  drift from the evidence.
- **Depends on:** B13, B19.
- **Spec:** PRD R08; TDD §5, §7, §11 T08; C-08.
- **Files:** `app/api/drafts.py`, `app/domain/drafts.py`,
  `apps/desk/src/routes/draft/*`, `services/api/tests/test_drafts.py`.
- **Tasks:**
  1. Render the template from verified references only, matching the net
     example text in TDD §5.
  2. Revalidate citations before freezing; reject if any citation is stale.
  3. Freeze immutable text, editor, references and a 24-hour deadline; one
     pending draft per case.
  4. Replacement submits a new draft with the prior draft id; the server
     invalidates the old one atomically and the old id stays invalid.
- **Acceptance:** T08 passes: the edited text is stored exactly, replacement
  invalidates the previous submission, and a stale revision returns 409.
- **Verify:** `npm run check -- services/api/tests/test_drafts.py`,
  `npm run e2e -- tests/e2e/test_draft.py`.
- **Evidence:** pytest output, the frozen payload JSON, audit rows.
- **Rollback:** revert; drafts are additive rows.

---

## Batch B21 · Review inbox: decisions, expiry, stale tab and roles

- **WP:** W05 · **Tests:** T09 · **Status:** PENDING (BLK-004 for independence)
- **Objective:** one reviewer, one decision, bound to one draft and revision.
- **Depends on:** B05, B20.
- **Spec:** PRD R09, §4; TDD §5, §7, §11 T09; C-08.
- **Files:** `app/api/decisions.py`, `apps/desk/src/routes/review/*`,
  `services/api/tests/test_decisions.py`, `tests/e2e/test_review.py`.
- **Tasks:**
  1. Reviewer role only; distinct from the author; one terminal decision per
     draft; `expected_revision` required; server time strictly before expiry.
  2. Refuse self-review, a duplicate decision, an expired draft and a stale tab,
     each with a distinct reason code and an audit row.
  3. Two-step confirmation in the UI; show the frozen inquiry, submitter,
     source differences and expiry.
  4. On a stale failure, explain why, link to the latest version and disable the
     stale action; create no receipt.
  5. An approval creates the `inquiry/{draft_id}` job (dispatch arrives in B22).
- **Acceptance:** T09 passes for every negative case; the rejection reason is
  visible; the API refuses what the UI disables.
- **Verify:** `npm run check -- services/api/tests/test_decisions.py`,
  `npm run e2e -- tests/e2e/test_review.py`.
- **Evidence:** pytest output, audit trail, screenshots.
- **Rollback:** revert; decisions are additive rows.

---

## Batch B22 · WF04 simulated dispatch and the receipt ledger

- **WP:** W06 · **Tests:** T10 · **Status:** PENDING
- **Objective:** at most one simulated receipt per action, and none for a
  superseded revision.
- **Depends on:** B14, B21.
- **Spec:** PRD R10; SAD §4; TDD §6 (WF04), §7, §9, §11 T10.
- **Files:** `automation/n8n/wf04-simulated-inquiry.json`,
  `app/api/internal/actions.py`, `app/receipts/service.py`,
  `services/api/tests/test_dispatch.py`.
- **Tasks:**
  1. `/internal/actions/check`, `/actions/commit`, `/actions/lookup`; the
     destination is fixed in application code.
  2. Commit path: return a prior receipt first; otherwise lock the parcel, verify
     the approval, current revision, deadline and absence of a prior receipt for
     the case revision, then insert the receipt and finish the job together.
  3. A stale revision cancels the action; a repeated request returns the original
     receipt; a lookup precedes any retry.
  4. WF04: look up receipt → check action → request mock delivery → verify →
     acknowledge.
- **Acceptance:** T10 passes: a lost success response is recovered by lookup; a
  race between dispatch and correction is proven in both orderings; zero
  obsolete receipts; exactly one receipt per action.
- **Verify:** `npm run workflows`,
  `npm run check -- services/api/tests/test_dispatch.py`.
- **Evidence:** receipt rows, the ordering log, pytest output.
- **Rollback:** unpublish WF04; receipts stay unique by constraint.

---

## Batch B23 · WF05 recovery, WF06 failure reporting and controlled replay

- **WP:** W06 · **Tests:** T11 · **Status:** PENDING
- **Objective:** no accepted work is lost, and failure is visible without
  leaking payloads.
- **Depends on:** B22.
- **Spec:** PRD R11; TDD §6 (WF05, WF06), §7, §9, §10, §11 T11; D-011; C-02; N-05, N-12.
- **Files:** `automation/n8n/wf05-recovery.json`, `wf06-failure-reporting.json`,
  `app/api/internal/recovery.py`, `app/api/incidents.py`, `app/api/jobs.py`,
  `services/api/tests/test_recovery.py`.
- **Tasks:**
  1. WF05 every 15 s: sweep expired leases and drafts, list up to 50 due ids,
     loop and wake WF01, record the oldest waiting time; a daily branch requests
     the retention task.
  2. WF06 error trigger: select workflow id, execution id and a safe category,
     then post an internal incident; no raw error payload leaves the node.
  3. `/jobs/fail`, `/jobs/sweep`, `/incidents`; retry at 15, 60 and 300 s honouring
     a longer `Retry-After`; quarantine after four attempts including expired
     leases.
  4. `GET /jobs` for lead and maintainer with states, attempts, next due time and
     last safe error; `POST /jobs/{id}/replay` requires a reason and a trace.
- **Acceptance:** T11 passes: 429, 5xx, an abandoned lease and exhausted attempts
  are each reproduced; one reasoned replay succeeds; WF06 fires with execution
  data disabled and stores a sanitized incident.
- **Verify:** `npm run workflows`,
  `npm run check -- services/api/tests/test_recovery.py`,
  `npm run demo -- --fault wf06`.
- **Evidence:** pytest output, incident row, sweep timeline, quarantine counts.
- **Rollback:** unpublish WF05 and WF06; revert.

---

## Batch B24 · Health summary, redacted export and retention

- **WP:** W06 · **Tests:** T12 · **Status:** PENDING
- **Objective:** the lead can see exposure and health; the export is safe to share.
- **Depends on:** B23.
- **Spec:** PRD R12; SAD §5; TDD §5, §10, §11 T12; D-017.
- **Files:** `app/api/health.py` (summary), `app/api/exports.py`,
  `app/retention/service.py`, `services/api/tests/test_exports.py`,
  `test_retention.py`.
- **Tasks:**
  1. `GET /health/summary`: queue counts, unresolved exposure counted once per
     REVIEW case, positive and absolute-negative differences separate, oldest due
     job age, failed attempts, dead letters, blocked cases, stale approvals,
     duplicate actions prevented, inference fallback rate, last successful sweep.
  2. `GET /cases/{id}/history`: allowlisted redacted JSON with cutoff time and
     next cursor; UTC timestamps.
  3. Retention: message text after 7 days, structured facts and audit after 30,
     active cases protected, maintenance role only, purge order respects
     dependencies, each run logged.
- **Acceptance:** T12 passes: summary counts match known cases; shortfall and
  overpayment totals are separate; the export contains no buyer text or contact
  data; retention refuses an active case.
- **Verify:** `npm run check -- services/api/tests/test_exports.py services/api/tests/test_retention.py`.
- **Evidence:** export JSON, count comparison, retention log.
- **Rollback:** revert; retention is additive and logged.

---

## Batch B25 · Paired replay harness and planted-fault detection

- **WP:** W07 · **Tests:** T13 · **Status:** PENDING
- **Objective:** detect a workflow that returns a plausible answer but takes an
  unsafe action.
- **Depends on:** B24.
- **Spec:** TDD §12, §11 T13; SAD §6.
- **Files:** `tests/replay/harness.py`, `tests/replay/scenarios/*.json`,
  `tests/replay/faults/*`, `scripts/tasks/replay.mjs`.
- **Tasks:**
  1. Start a fresh isolated Compose project per run with its own databases and
     mock endpoints; deny egress; fail setup if a live credential or destination
     is present.
  2. Freeze manifest, seeds, clock schedule and expected outcomes; feed the same
     events in the same order; control ordering with test barriers.
  3. Capture redacted calls, revisions, transitions, decisions, receipts, pending
     work and outbound attempts; compare against expected results and then
     between bundles.
  4. Plant the four faults from TDD §12 in an isolated copy and confirm each is
     detected.
- **Acceptance:** four of four planted faults detected; zero false alarms on the
  unchanged control; report includes wall time and the smallest failing sequence.
- **Verify:** `npm run replay -- --bundle baseline --bundle candidate`.
- **Evidence:** replay report JSON and the fault-detection table.
- **Rollback:** harness only; delete run directories.

---

## Batch B26 · Concurrency, race and restart reconciliation suite

- **WP:** W07 · **Tests:** T13, T14 · **Status:** PENDING
- **Objective:** prove the ordering guarantees under real contention and restart.
- **Depends on:** B25.
- **Spec:** PRD N01, N02; TDD §7, §10, §11 T13 and T14; SAD §3, §6.
- **Files:** `tests/concurrency/*`, `tests/restart/*`.
- **Tasks:**
  1. Fifty trials per forced ordering: approval against correction, dispatch
     against correction, two workers, two decisions.
  2. Shuffle equivalent inputs 100 times with recorded seeds.
  3. Stop n8n after an accepted event; restart with one webhook lost; disable the
     error endpoint; reconcile every accepted id to a terminal or scheduled state.
  4. Restore an isolated backup and compare counts.
- **Acceptance:** identical final facts, no duplicate effects, zero obsolete
  receipts; every committed event accounted for after restart.
- **Verify:** `npm run check -- tests/concurrency tests/restart`.
- **Evidence:** trial matrix and reconciliation report.
- **Rollback:** test-only.

---

## Batch B27 · Performance workload harness and reports

- **WP:** W07 · **Tests:** T15 · **Status:** PENDING
- **Objective:** measured latency and throughput on the real host, misses included.
- **Depends on:** B26.
- **Spec:** PRD N03; TDD §10, §11 T15; C-03, C-04.
- **Files:** `tests/perf/seed_1000.py`, `tests/perf/read_latency.py`,
  `tests/perf/correction_latency.py`, `tests/perf/bulk_ingest.py`,
  `evidence/reports/*.json`.
- **Tasks:**
  1. Seed 1,000 parcels; warm with 50 reads; make 500 case-detail requests at
     concurrency five through the gateway; report nearest-rank p95 and errors.
  2. Run 100 corrections at one per second with the notification path available;
     measure committed input to current result from server times; report the
     sweep-only bound separately (C-03).
  3. Import 1,000 mixed payout rows, kill a worker after a chunk and resume;
     show terminal counts summing to 1,000, elapsed time and peak memory.
  4. Publish hardware, limits and versions with the results (C-04).
- **Acceptance:** reports exist with raw timings; nearest-rank p95 used; any miss
  is preserved and explained; environment recorded.
- **Verify:** `npm run perf -- --all`.
- **Evidence:** `evidence/reports/*.json` with counts, timings and environment.
- **Rollback:** test-only.

---

## Batch B28 · Security and privacy suite with marker scans

- **WP:** W07 · **Tests:** T17 · **Status:** PENDING
- **Objective:** prove that authority, scope and privacy hold under attack.
- **Depends on:** B24.
- **Spec:** PRD N05; SAD §5; TDD §9, §11 T17.
- **Files:** `tests/security/*`, `scripts/tasks/scan.mjs`.
- **Tasks:**
  1. Cross-merchant reads, writes and exports; every role-matrix denial; forged
     requests; CSRF and origin checks; throttling.
  2. Egress probe from the internal network; assertion that no external request
     succeeds.
  3. Seed unique markers in fixtures, then scan logs, exports, screenshots,
     workflow JSON and the database for them; the scan fails the build if found.
  4. Scan n8n exports for pinned data, credential bindings, URLs and auth headers.
- **Acceptance:** zero forbidden reads or writes; zero marker hits; a deliberately
  leaked marker makes the scan fail.
- **Verify:** `npm run check -- tests/security`, `npm run scan`.
- **Evidence:** scan report and the negative-test matrix.
- **Rollback:** test-only.

---

## Batch B29 · Metrics counters and the optional monitoring profile

- **WP:** W07 · **Tests:** part of T15 · **Status:** PENDING
- **Objective:** bounded, useful signals without identifiers in labels.
- **Depends on:** B24.
- **Spec:** TDD §10; SAD §2; D-021.
- **Files:** `app/observability/metrics.py`, `infra/monitoring/*`,
  `scripts/tasks/heartbeat.mjs`, `services/api/tests/test_metrics.py`.
- **Tasks:**
  1. Counters for accepted events by outcome, duration by job kind, oldest due
     job age, failed attempts, dead letters, blocked cases, stale approvals,
     duplicate actions prevented and inference fallback rate.
  2. Labels bounded to enumerations; never an order id, parcel id or message text.
  3. Prometheus and Grafana behind a Compose profile that stays off by default.
  4. `heartbeat` task polls `/health/summary` and exits non-zero when the last
     successful sweep is older than two minutes.
- **Acceptance:** a metrics scrape contains no identifier; both profile states
  work; the heartbeat detects a stopped sweep.
- **Verify:** `npm run check -- services/api/tests/test_metrics.py`, `npm run heartbeat`.
- **Evidence:** metrics sample, heartbeat output with both outcomes.
- **Rollback:** the profile is optional; revert.

---

## Batch B30 · Handover: clean install, restore, manifest and walkthrough

- **WP:** W08 · **Tests:** T18 · **Status:** PENDING
- **Objective:** another developer can rebuild, restore and demonstrate the system.
- **Depends on:** B25, B26, B27, B28, B29.
- **Spec:** SOW D05, W08, §4, §5; SAD §6; TDD §11 T18.
- **Files:** `docs/SETUP.md`, `docs/OPERATIONS.md`,
  `docs/RECOVERY_RUNBOOK.md`, `docs/KNOWN_LIMITATIONS.md`,
  `docs/EVIDENCE_INDEX.md`, `docs/walkthrough.md`, `evidence/manifest.json`.
- **Tasks:**
  1. Fresh install from `.env.example`; rebind workflows; apply migrations; seed.
  2. Run both reference paths: correction during review, and approval followed by
     a correction that preserves the receipt.
  3. Back up both databases off-volume, restore into an isolated copy with
     dispatch disabled, reconcile counts, then enable scheduled work.
  4. Produce the version manifest with image digests, package locks, workflow
     ids and model id; a short walkthrough; screenshots; known limitations.
  5. Write the T18 report with resolved deviations or explicit exceptions.
- **Acceptance:** T18 passes on a clean environment; restore verified; every
  accepted id reconciled; limitations listed (plaintext backups, solo reviewer,
  TypeScript 5.9, metrics off, n8n licence boundary).
- **Verify:** `npm run doctor`, `npm run up`, `npm run migrate`, `npm run seed`,
  `npm run workflows`, `npm run demo`, `npm run backup`, `npm run restore-check`.
- **Evidence:** `evidence/manifest.json`, restore report, walkthrough recording.
- **Rollback:** documentation only.

---

## Plan summary

| Group | Batches | Count |
|---|---|---|
| Baseline | B00 | 1 |
| Foundation (W01) | B01–B08 | 8 |
| Intake (W02) | B09–B11, B14 | 4 |
| Calculation (W03) | B12–B13 | 2 |
| Language (W04) | B15–B17 | 3 |
| Desk (W05) | B18–B21 | 4 |
| Recovery (W06) | B22–B24 | 3 |
| Verification (W07) | B25–B29 | 5 |
| Handover (W08) | B30 | 1 |
| **Total** | **B00–B30** | **31** |

**First executable batch:** B01 (needs only Node and git; no blocker).
**First batch gated on a blocker:** B02 (BLK-001).








