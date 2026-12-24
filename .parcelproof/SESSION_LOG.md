# SESSION LOG — ParcelProof

Newest entry first. One entry per working session. Never rewrite history; add a
new entry if something was wrong.

---
## S-008 · 2026-12-24 · Batch B05 — Sessions, roles, CSRF, seeded identities, service scopes

**Operator:** Cline · **Batch:** B05 (W01) · **Result:** **PASS** (evidence E-007, commit `1f8ccc1`)

### What changed

- **Authentication** (`services/api/app/auth/`): Argon2id hashing with rehash on
  login, opaque server sessions (32-byte token, SHA-256 stored), 30-minute sliding
  idle and 8-hour absolute expiry, rotation at login, revocation on logout.
  `Secure`/`HttpOnly`/`SameSite=Lax` cookies; `Secure` is not configurable.
- **Endpoints:** `GET /v1/auth/csrf`, `POST /v1/auth/login`,
  `POST /v1/auth/logout`, `GET /v1/auth/me`, and `GET /internal/whoami`
  (machine-only, kept out of the OpenAPI document).
- **CSRF and origin:** `BrowserSecurityMiddleware` checks `Origin` against
  `API_ALLOWED_ORIGINS`, then double-submits `X-CSRF-Token` against the readable
  `pp_csrf` cookie, and additionally requires the value derived from the session
  token. No CORS middleware: the desk is same-origin.
- **Authorization:** PRD §4 as eight capabilities in `app/auth/policy.py`, deny by
  default, with `require_capability` / `require_service` dependencies, merchant
  scope taken from the session, and a distinct-person rule for draft decisions.
- **Machine authentication:** service tokens `pps_<id>.<secret>` resolved against
  `source_credentials`, authorised by an explicit allowlist, with revocation and
  digest-only storage.
- **Seeding:** `npm run seed` (throwaway `api-seed` container, application
  identity) creates one merchant and the analyst/reviewer/lead/maintainer plus an
  automation credential; deterministic ids make it idempotent; refuses a non-sandbox
  environment; `--check` inspects without writing.
- **Schema:** one revision, `9a1c4f7b2d30`, extending `source_credentials` with
  `kind`, `allowed_operations` and a nullable `courier_id` plus four CHECKs.
- **Also:** a 503 `DEPENDENCY_UNAVAILABLE` handler for database outages, ten new
  named error codes with their own statuses, `docs/AUTH.md`, and
  `app/tools/auth_smoke.py` for a live check that needs no password.

### Verified

- Preflight: `doctor` 0, `doctor --db` 0, `migrate -- --check` consistent,
  B01 45/45, B02 54/54, B03 41/41, B04 25/25, `check` 0, readiness 200.
- `npm run check`: ruff pass, format pass, **232 pytest passed**, contract diff
  pass.
- B05 suites: 89 pytest tests plus 5 Node checks; all 30 acceptance scenarios have
  a named test.
- `npm run seed` twice: identical counts and identical password hashes; `--check`
  reports every identity active and matching.
- Live: `python -m app.tools.auth_smoke http://api:8000` → 7 probes, 0 failures,
  including a `Secure` non-`HttpOnly` CSRF cookie and a generic 401 for a wrong
  password.
- Migration downgrade and re-upgrade both exercised on the real database.

### Two defects found by running, not reading

Both were caught by executing the code, which is why the batch re-ran each layer
before and after every step:

1. `GET /v1/auth/csrf` handed out a random pre-session token even when the caller
   was already signed in, so the session-bound CSRF check rejected the very next
   mutation. The endpoint now returns the token derived from the session when one
   is present (found by the session-rotation test).
2. The first revision id (`0002_service_scopes`) broke B04's migration contract,
   which asserts `^[0-9a-z]+$`. Rather than loosen another batch's test, the
   revision was renamed to `9a1c4f7b2d30` and the migration was downgraded and
   re-applied — which had the side benefit of proving the downgrade path.

### Deliberately not done

No B06 gateway or TLS, no n8n, no frontend, no model, no workflow JSON, no
registration, no password recovery, no multi-merchant switching, no new Docker
service beyond the one-off seeder, no FlowForge contact, no remote push, no secret
printed or committed.

### Open, carried to B06

- Browser end-to-end login cannot be verified until the HTTPS gateway exists: the
  cookies are `Secure`. Recorded in `docs/AUTH.md` §9 rather than claimed.
- BLK-003 (local TLS trust) must be decided before B06; BLK-005 before B07.
- WCH-009 (FlowForge containers stopped) is unchanged and untouched.

### Next session

Decide BLK-003, then **B06 — gateway, local TLS and single origin**.

---


## S-007 · 2026-12-24 · Batch B04 — Data model, migrations, invariants and indexes

**Operator:** Cline · **Batch:** B04 (W01) · **Result:** **PASS** (evidence E-006)

### What was built

The complete schema, delivered as one reviewed Alembic revision
(`bcf44cc3e960`) rather than hand-written SQL:

- 28 tables in schema `app` across six model modules, plus `app.alembic_version`.
- Merchant scope enforced by compound foreign keys, so a cross-merchant link is
  impossible at the database level (D-042).
- One append-only evidence table, one mutable head per slot, non-overlapping fee
  agreements enforced by an exclusion constraint (D-043).
- 57 foreign keys, 103 checks, 27 uniques, 80 indexes (11 partial), 1 exclusion.
- The migration also asserts the privilege matrix, so a clean database is
  configured exactly like the original (D-044).
- `npm run migrate` runs Alembic in a throwaway `api-migrate` container as
  `parcelproof_migrator`, then records the head in `.env`.

### Two defects found by running, not reading

1. A clean install reported success and created nothing: `CREATE SCHEMA` ran
   inside an implicit transaction that was discarded. Fixed by committing the
   bootstrap before configuring the context.
2. A fresh database had no runtime grants, because B02's default privileges are
   per-database. The migration now re-asserts them.

Neither would have been caught by reading the migration.

### Test-first

The invariant and permission suites existed before the schema: they failed with
`relation "app.cases" does not exist`. After the migration they report 145 pytest
checks, and `tests/b04` adds 25 Node checks for clean install, repeatability,
downgrade, contract and readiness.

### Verification

| Command | Exit | Result |
|---|---|---|
| `npm run migrate` | 0 | `bcf44cc3e960` applied; expectation written to `.env` |
| `npm run migrate -- --check` | 0 | `[pass] revision consistency` |
| `npm run check` | 0 | ruff clean · 143 passed · 2 contract passed |
| `python -m pytest` (all) | 0 | **145 passed** |
| `npm run test:b01` | 0 | 45/45 |
| `npm run test:b02` | 0 | 54/54 |
| `npm run test:b03` | 0 | 41/41 |
| `npm run test:b04` | 0 | 25/25 |

### B02 carry-forward closed

Denials were re-asserted on the real `audit`, `source_events` and `receipts`
tables. Each test first resolves the relation with `to_regclass`, then asserts
SQLSTATE **42501** for UPDATE and DELETE — so a permission denial can never be a
missing table in disguise. `n8n_owner` is refused at CONNECT. No runtime role
owns a table.

### Test changes outside the batch

`tests/b01/dispatcher.test.mjs` moved `migrate` out of its deferred list and now
asserts it is implemented (B01 still 45/45). One B03 readiness test changed from
asserting "unenforced" to asserting the enforced revision, because B04 is what
configures it — the assertion is stricter than before.

### Cleanup and isolation

Three disposable databases (`parcelproof_b04_gen`, `_clean`, `_empty`) were
created and dropped; `pg_database` lists only `n8n`, `parcelproof`, `postgres`.
The real database was never reset and no Docker storage was moved.

### Observation — FlowForge stopped during the session

At the end of the session `docker compose ls` showed `flowforge exited(5)`, and
`docker inspect` gave `FinishedAt = 2026-12-24T15:24:16Z`, exit code 0, with
`restart=unless-stopped` — so a daemon restart would have brought them back; an
explicit stop did not. Every command issued in this session was scoped with
`-p parcelproof`, used the ParcelProof compose file, or was read-only
(`docker ps`/`inspect`/`stats`) or an `exec` into a ParcelProof container, so
there is no evidence this work stopped them. The cause cannot be identified from
inside ParcelProof, and the containers were **not** restarted because FlowForge is
out of bounds (AGENTS §7). The owner should start them if they are wanted.
Recorded as WCH-009.

### Next session

**B05 — sessions, roles, CSRF, seeded identities and service scopes.** The schema
is ready for it: `users`, `memberships` and `sessions` exist, `password_hash` is
free for B05 to fill, and `source_credentials.secret_hash` is waiting for the
service-scope allowlist (M-12). BLK-003 still gates B06; BLK-005 gates B07.

---


## S-006 · 2026-12-24 · Batch B03 — API skeleton, health, error envelope, OpenAPI export

**Operator:** Cline · **Batch:** B03 (W01) · **Result:** **PASS** (evidence E-005)

### What was built

A FastAPI service in `services/api` on Python 3.13, built from a digest-pinned
image, reachable only on `parcelproof_internal` with no published host port.

- `GET /health/live` → 200 with service name and version.
- `GET /health/ready` → 200 only when the database answers and (once declared)
  the schema revision matches; otherwise 503 with a stable code and a `checks`
  object.
- One error envelope `{code, message, trace_id}` across 400/401/403/404/405/409/
  410/413/415/422/500/503, with `X-Trace-ID` on every response.
- JSON logs, one line per request, sensitive values redacted, `uvicorn.access`
  disabled so no client address is written.
- `contracts/openapi.json` and `contracts/reason-codes.json`, both generated and
  diffed by `npm run check -- --contract`.
- `npm run check` implemented: ruff, format check, pytest and the contract diff,
  all inside `parcelproof-api:test`.

### Test-first

The suite existed before the application: the first container run failed with
`ModuleNotFoundError: No module named 'app.config'` (exit 4). The same suite then
reported 83 passed, including 3 tests against the real database.

### Verification

| Command | Exit | Result |
|---|---|---|
| `npm run check` | 0 | ruff clean · `81 passed, 2 deselected` · `2 passed` (contract) |
| `python -m pytest` (all, in container) | 0 | **83 passed** |
| `pytest -m live_db` | 0 | 3 passed against `parcelproof` |
| `npm run test:b01` | 0 | 45/45 |
| `npm run test:b02` | 0 | 54/54 |
| `npm run test:b03` | 0 | 41/41 |
| `npm run --silent check -- --contract` | 0 | 2 passed |
| `npm run --silent check -- --lint` | 0 | 23 files already formatted |
| `npm run up` | 0 | api + db healthy, storage `D:` 729.5 GiB |
| `npm run --silent doctor -- --db` | 0 | 16 pass, 0 warn, 0 fail, 1 info |

### Live behaviour observed

- `docker restart parcelproof-api` → healthy in 13 s, live 200, ready 200.
- `compose stop db` → ready **503 `DEPENDENCY_UNAVAILABLE`** while live stayed
  **200**; no host, port, driver or traceback in the body. `compose start db` →
  healthy, ready **200**.
- Logs contain exactly one JSON line per request with the same trace ID as the
  response header.

### Changed outside the batch's own files

`tests/b01/dispatcher.test.mjs` listed `check` among the deferred tasks. B03
implements it, so that entry moved to a still-pending task and a new assertion
records that `check` is implemented. B01 still passes 45/45; the change is noted
in the evidence because it edits a passed batch's test.

### Resources

Images 257 MB (`local`) and 315 MB (`test`); container 57 MiB of 512 MiB; Docker
data disk 10.832 → 11.363 GiB; `C:` unchanged at 29.57 GiB free.

### Not done (deliberately)

No B04 tables or migrations, no authentication, no business route, no n8n
workflow, no desk UI, no model, no FlowForge change, no remote push.

### Next session

**B04 — data model, migrations, invariants and indexes.** Keep Alembic's version
table in `app` (D-039), set `PARCELPROOF_EXPECTED_SCHEMA_REVISION` once the first
migration lands, and re-assert the B02 permission denials against the real
`audit`, `source_events` and `receipts` tables.

---


## S-005 · 2026-12-24 · Infrastructure — Docker Desktop storage migrated to `D:\DockerData`

**Operator:** Cline · **Type:** infrastructure maintenance (not a batch) · **Result:** **PASS** (evidence E-004)

### What happened

The operator completed the Docker Desktop GUI step (Settings → Resources →
Advanced → Disk image location → `D:\DockerData`). This session verified the
outcome and closed BLK-001.

### Verified — physical location

- `D:\DockerData\DockerDesktopWSL\disk\docker_data.vhdx` — **10.832 GiB**.
- WSL registry `BasePath` for `docker-desktop` →
  `\\?\D:\DockerData\DockerDesktopWSL\main`.
- `%APPDATA%\Docker\settings-store.json` → `CustomWslDistroDir = D:\DockerData\DockerDesktopWSL`.
- `C:\Users\jisan\AppData\Local\Docker\wsl` holds **0 files**; `docker_data.vhdx`
  on `C:` no longer exists (removed by Docker Desktop, not by this session).

### Verified — data and inventory

| Check | Result |
|---|---|
| Containers / images / networks / volumes | 6 / 13 / 6 / 4 — identical to `inventory-before.json` |
| FlowForge Supabase | 102 user tables, 24 live rows, 5 databases; volume creation date preserved |
| ParcelProof | `parcelproof` + `n8n`, 5 identities, schema `app` owned by `parcelproof_owner`, migrator `inherit_option=false` |
| Restart persistence | full `docker desktop stop` → `start`: marker row survived, counts unchanged, disk still on `D:` |

### Storage before and after

| Point | `C:` free | `D:` free |
|---|---|---|
| Before migration | 18.69 GiB | 740.86 GiB |
| **After migration** | **29.59 GiB (+10.90 reclaimed)** | **729.94 GiB** |

### Code and configuration

- `.env` (git-ignored): `PARCELPROOF_DOCKER_DRIVE=D:`.
- `.env.example`: key documented; `init-env` regenerates it.
- `scripts/lib/probe.mjs`: new `effectiveEnv()` merges `.env` under the process
  environment; `collectSnapshot()` uses it so the drive override is honoured.
- `scripts/tasks/up.mjs`: storage floor uses the same merged environment.
- `tests/b02/docker-drive.test.mjs`: 5 new checks (b02 49 → 54).

### Commands

| Command | Exit | Result |
|---|---|---|
| `npm run doctor` | 0 | 12 pass, 0 warn, 0 fail · `D:` 729.93 GiB · status `pass` |
| `npm run --silent doctor -- --db` | 0 | 16 pass, 0 warn, 0 fail, 1 info |
| `npm run --silent doctor -- --json` | 0 | `storage.drive=D:`, B02 `preferred`, B07 `preferred` |
| `npm run test:b01` | 0 | 45/45 |
| `npm run test:b02` | 0 | 54/54 |
| `npm run --silent up -- --dry-run` | 0 | `drive: D:`, 729.93 GiB |

### Remaining Docker storage on `C:`

Docker Desktop application 3,344 MB; `~/.docker/cli-plugins` 702 MB (tooling);
logs 22 MB; settings 0.7 MB. **No images, containers, volumes or build cache.**
Application and tooling stay on `C:` by policy.

### Records updated

`BLOCKERS.md` (BLK-001 resolved, WCH-006 closed, WCH-008 opened), `DECISIONS.md`
(D-035), `PROJECT_STATE.md`, `DEVELOPMENT_LEDGER.md` (E-004), `SESSION_LOG.md`,
`docs/ENVIRONMENT_AUDIT.md`. Evidence: `evidence/runs/2026-12-24-docker-migration-*`.

### Notes

- Two `doctor` runs executed concurrently can false-fail the port check because
  the availability probe binds each port briefly. Sequential runs are clean.
- `D:` is an HDD; expect slower container/volume I/O (WCH-008).

### Next session

Resume **B03 — API skeleton** (T01/T02, W02). Do not start until the operator
confirms. Backup at `D:\DockerBackup\20261224-191441` is retained.

---

## S-004 · 2026-12-24 · Batch B02 — Compose topology, PostgreSQL 18.7, five identities

**Operator:** Cline · **Batch:** B02 (W01) · **Result:** **PASS** (evidence E-003)

### Product owner decision applied

D-030 (stage-specific storage policy) recorded: <10 GiB hard failure, 10–<15
insufficient for B02, **15–<20 B02 permitted with monitoring**, ≥20 preferred,
B07 keeps 20 GiB. BLK-001 cleared **for B02 only**; WCH-006 tracks the B07 gate,
WCH-007 the 15 GiB mid-batch floor.

### Pre-flight

`npm run doctor` **0** · `doctor --json` **0** (C: 18.77 GiB, `warn`) ·
`npm run test:b01` **0**. Docker 29.10.2, Compose 5.8.1.

### What was built

- `infra/compose/compose.yaml` — project `parcelproof`, `parcelproof_internal`
  (`internal: true`), `parcelproof_pgdata`, `postgres:18.7@sha256:5bf055c7…`,
  no host port, 1536 MB limit, `pg_isready` healthcheck.
- `infra/postgres/init/01-roles.sql` + `02-databases.sql` — five identities,
  two databases, least-privilege defaults, idempotent.
- `scripts/lib/storage-policy.mjs`, `compose.mjs`, `db-probe.mjs`;
  `scripts/tasks/up.mjs`, `down.mjs`, `init-env.mjs`.
- Doctor `schemaVersion 2` with a separate `readiness` section and `--db`.
- `tests/b02/` — 49 checks.

### Defects found and fixed during the batch

1. **`--env-file` is consumed by Node 24** anywhere in argv, so the task flag
   became `--env-path` (D-033).
2. **Migrator inherited owner rights.** `GRANT … TO migrator` on PostgreSQL 16+
   stores `inherit_option=true`, which overrides `ALTER ROLE … NOINHERIT`; a
   plain migrator session could create objects it owned, bypassing default
   privileges. Fixed with `WITH INHERIT FALSE` (D-032) and a regression test.
3. **postgres:18 volume path** is `/var/lib/postgresql`, not `…/data` (D-034).
4. **`up` health poll** appended `ps` to the `up -d` argv; fixed.
5. **Loopback is trusted** in the image's `pg_hba.conf`, so password tests
   connect over the container IP instead.

### Verification

| Command | Exit | Result |
|---|---|---|
| `npm run --silent init-env` | 0 | `.env` with 15 secrets, values not printed |
| `npm run --silent up -- --dry-run` | 0 | project-scoped command, nothing executed |
| `npm run --silent up` | 0 | `parcelproof-db` running and healthy |
| `npm run --silent doctor -- --db` | 0 | 15 pass, 1 warn, 0 fail, 1 info |
| `node --test "tests/b01/*.test.mjs"` | 0 | 45/45 |
| `node --test "tests/b02/*.test.mjs"` | 0 | 49/49 |

Storage 18.77 → **18.73 GiB** (above the 15 GiB floor). FlowForge untouched:
5 containers, 3 volumes, 2 networks unchanged; only `postgres:18.7` pulled.

### Carry-forward

Re-run the permission assertions against the real `audit`, `source_events` and
`receipts` tables in **B04** — B02 used the representative `app.b02_probe_audit`.

### Not done, by instruction

No B03, no n8n workflow, no prune, no Docker storage relocation, no change to
FlowForge or the frozen specifications, no remote push.

### Next session

**B03 — API skeleton, health, error envelope, OpenAPI export.**

---

## S-003 · 2026-12-24 · B02 pre-flight — BLK-001 verification (B02 NOT started)

**Operator:** Cline · **Mode:** read-only verification, then stop
**Batch:** B02 requested · **Result:** **BLOCKED** — BLK-001 still open

### What was asked

Verify the real Docker Desktop storage drive (not `SystemDrive` by assumption),
confirm ≥ 20 GiB free, and only then execute B02.

### What was verified

- Docker storage drive is **`C:`**, confirmed three ways: WSL registry
  `BasePath` for `docker-desktop` (`\\?\C:\…\Docker\wsl\main`),
  `%LOCALAPPDATA%\Docker\wsl\disk\docker_data.vhdx` (10.76 GiB) plus
  `wsl\main\ext4.vhdx` (0.09 GiB), and `docker system df` (images 7.731 GB,
  containers 1.2 MB, volumes 177.1 MB). D-028 is now **Accepted**.
- **`C:` has 17.45 GiB free — 2.55 GiB short of the 20 GiB gate.**
- `D:` has 751.64 GiB free; `E:` 27.12 GiB.
- Pinned image set needs **0.77 GiB** compressed in total (postgres 0.16, n8n
  0.29, runners 0.18, caddy 0.02, python 0.04, node 0.08).
- `postgres:18.7` still resolves to `sha256:5bf055c7…`, matching the P01 pin.
- `%APPDATA%\Docker\settings-store.json` has no data-folder key, so relocation
  is a Docker Desktop UI action.

### Commands and exit codes

| Command | Exit | Result |
|---|---|---|
| `npm run doctor` | **0** | 10 pass, 2 warn, 0 fail, 1 info |
| `npm run --silent doctor -- --json` | **0** | `storage.drive=C:`, `freeGiB=17.45`, `status=warn` |
| `npm run --silent doctor -- --json --out evidence/runs/2026-12-24-blk001-doctor.json` | **0** | evidence written |
| `npm run test:b01` | **0** | 47 tests, 47 pass, 0 skipped |
| `docker system df`, `docker images`, `docker info` | 0 | read-only inventory |

### Why B02 did not start

The gate is explicit: ≥ 20 GiB free on the Docker storage drive. The measured
value is 17.45 GiB. B01's own failure rule (below 10 GiB) still passes, which is
why `doctor` exits 0 with a warning. Per the session instruction, the batch
stopped before any infrastructure change.

**Nothing was created for B02:** no `infra/` directory, no Compose file, no
image pulled, no container started, no database, no secrets, no `.env`. FlowForge
untouched; no prune; no file deleted; no storage moved.

### Files written

- `evidence/runs/2026-12-24-blk001-verification.md`
- `evidence/runs/2026-12-24-blk001-doctor.json`
- Updated: `BLOCKERS.md` (BLK-001 measurement), `DECISIONS.md` (D-028 Accepted),
  `ENVIRONMENT_AUDIT.md` §11, `PROJECT_STATE.md`, `SESSION_LOG.md`,
  `docs/DEVELOPMENT_PLAN.md` (B02 note)

### Next session

Product owner clears BLK-001 by one of: (A) free ≥ 2.55 GiB on `C:` outside
Docker; (B) move the Docker disk image to `D:` and set
`PARCELPROOF_DOCKER_DRIVE=D:`; (C) record a decision lowering the gate. Then
re-run `npm run doctor` and start **B02**.

---

## S-002 · 2026-12-24 · Batch B01 — Task runner, `doctor`, repository skeleton

**Operator:** Cline · **Mode:** implement one batch, read-only host inspection
**Batch:** B01 (W01) · **Result:** **PASS** (evidence E-002)

### Inputs read

`AGENTS.md`, `ParcelProof-Roadmap.md` (new, untracked at session start),
`.parcelproof/{PROJECT_STATE,DEVELOPMENT_LEDGER,BLOCKERS}.md`, the B01 section
of `docs/DEVELOPMENT_PLAN.md`, and `.parcelproof/DECISIONS.md` for D-007.

### Method

Tests first (TDD §1.4). Wrote four suites with simulated snapshots, ran them to
confirm the red phase (**29 tests, 1 pass, 28 fail**), then implemented until
green (**47 tests, 47 pass**).

### Files created

- `package.json` — script aliases only, no dependencies, `engines.node >= 24`
- `.editorconfig`, `.env.example` (15 secret placeholders, no real values)
- `scripts/task.mjs` — dispatcher: 17 tasks, `doctor` implemented, 16 deferred
- `scripts/lib/commands.mjs`, `env-file.mjs`, `probe.mjs`, `doctor-core.mjs`
- `scripts/tasks/doctor.mjs`
- `tests/b01/{dispatcher,doctor-core,doctor-cli,env-example}.test.mjs` + `helpers/snapshot.mjs`
- `evidence/runs/2026-12-24-b01-{doctor.json,exit-codes.md,tests.tap}`

### Verification (exit codes checked immediately after each command)

| Command | Exit | Result |
|---|---|---|
| `npm run doctor` | 0 | 10 pass, 2 warn, 0 fail, 1 info |
| `npm run doctor -- --json` | 0 | JSON after npm banner |
| `npm run --silent doctor -- --json` | 0 | parses: schemaVersion 1, batch B01 |
| `node scripts/task.mjs not-a-real-task` | 2 | unknown task + usage |
| `node scripts/task.mjs up` | 2 | not implemented, batch B02 |
| `npm run --silent up` / `--silent check` | 2 | same, batches B02 / B03 |
| `npm run test:b01` | 0 | 47 tests, 47 pass, 0 skipped |

### Findings

- `C:` measured **17.45 GiB free**: passes the 10 GiB B01 failure rule, warns
  against the 20 GiB B02/B07 readiness target. BLK-001 is unchanged and still
  blocks B02.
- Node 24.21 rejects a bare directory for `--test`; the glob form is required
  (D-027).
- Docker Desktop's `settings-store.json` exposes no data-folder key, so the
  measured drive defaults to `SystemDrive` with a `PARCELPROOF_DOCKER_DRIVE`
  override (D-028, proposed).
- Five FlowForge containers and their images were listed read-only and left
  untouched. No image pulled, no container started, no dependency installed.
- `npm run doctor -- --json` prints the npm banner before the JSON; machine
  parsing needs `npm run --silent doctor -- --json`.

### Decisions raised

D-026 (doctor contract: exit codes, schema, two storage thresholds, presence-only
secrets), D-027 (test glob), D-028 (Docker drive assumption, proposed),
D-029 (momentary loopback bind for port availability).

### Not done, by instruction

No dependency installation, no image pull, no container start or stop, no n8n
workflow generation, no change to FlowForge, no edit to the frozen specification
documents, no B02 work.

### Next session

**B02 — Compose topology, PostgreSQL 18.7 and five identities**, after BLK-001
is cleared (2.55 GiB shortfall) or the Docker disk image is moved to `D:`.

---

## S-001 · 2026-12-24 · Phase P01 — Project initialization and readiness audit

**Operator:** principal architect / n8n engineer / ML engineer / technical lead
**Mode:** read-only audit, then documentation only
**Duration:** single session

### Inputs read completely

- `ParcelProof-PRD.md` (6 sections, 12 requirements R01–R12, 6 measures N01–N06)
- `ParcelProof-SAD.md` (6 sections, component and trust model)
- `ParcelProof-TDD.md` (12 sections, API, workflows WF01–WF06, tests T01–T18)
- `ParcelProof-SOW.md` (5 sections, D01–D05, W01–W08, M0–M4)
- Confirmed `ParcelProof-v1.0.zip` contains the same four documents under the
  older name (identical byte sizes) and `ParcelProof-Specifications.pdf` is the
  frozen PDF copy. None of these files were modified.

### Actions taken

1. Read all specifications; extracted requirements, roles, invariants, tests.
2. Audited the host: OS, Git, Node, npm, Python, pip, uv, Docker, Compose,
   WSL2, RAM, disk, listening ports, containers, images, networks, volumes.
3. Checked current official sources for every proposed dependency:
   n8n Docker documentation and v2.0/v3.0 breaking-change pages, n8n database
   support policy, n8n SSRF protection, n8n task runners, n8n execution
   settings, n8n Schedule Trigger, PostgreSQL versioning policy, Node.js
   release schedule, PyPI metadata, npm registry metadata, Docker Hub digests.
4. Wrote the project management baseline and four planning documents.
5. Initialised a local git repository on branch `main`. No remote, no push.

### Key findings

- n8n current stable is **3.7.6**, not the 1.x-era behaviour the TDD assumes.
  n8n 3.x requires Docker, renamed Activate to Publish, removed the Start node,
  deprecated internal task runners, and removed Local File/URL sources from
  Execute Sub-workflow.
- n8n supports PostgreSQL 17 and 18 only (16 for compatibility). PostgreSQL 19
  is released but not supported by n8n.
- `typescript@latest` is 7.1.2 but `typescript-eslint` peer range is `<6.1.0`,
  so TypeScript is pinned to 5.9.3.
- PostgreSQL and n8n are **not installed on the host** and will not be; both
  run in Docker. Node 24.21.0, npm 11.19.0, Python 3.14.4, pip 26.1.1, uv and
  Git 2.54.0 are present.
- Docker Desktop allocates 7.677 GiB RAM and 8 CPUs; `C:` has **17.47 GB free**
  and holds the Docker disk image — raised as critical blocker BLK-001.
- FlowForge's Supabase stack is running on 54321/54322/54324 with its own
  networks and volumes. Ports 8443, 5678 and 5432 are free. No conflict.
- No `make`, no `task`, PowerShell 5.1 only — the task runner must be Node.
- Nine specification gaps were found that need explicit decisions; three of
  them are product-visible (unmatched search, unlinked messages, job list).

### Files created

`AGENTS.md`, `README.md`, `.gitignore`, `.gitattributes`,
`.parcelproof/PROJECT_STATE.md`, `.parcelproof/DEVELOPMENT_LEDGER.md`,
`.parcelproof/DECISIONS.md`, `.parcelproof/BLOCKERS.md`,
`.parcelproof/SESSION_LOG.md`, `docs/DEVELOPMENT_PLAN.md`,
`docs/ENVIRONMENT_AUDIT.md`, `docs/ARCHITECTURE_REVIEW.md`,
`docs/REQUIREMENTS_TRACEABILITY.md`

### Decisions raised

D-001 … D-025 (see `DECISIONS.md`). Two are `Proposed` and need a later batch
to confirm: D-008 (Caddy internal CA) and D-010 (n8n SSRF allowlist).

### Blockers raised

BLK-001 (critical, disk), BLK-002 (evaluation dataset), BLK-003 (local TLS
trust), BLK-004 (second reviewer), BLK-005 (runners container). Watch list
WCH-001 … WCH-005.

### Verification

- All four documents read in full; no edits to specification files.
- Environment facts produced by live commands, not assumed.
- Version claims sourced from primary registries and vendor documentation.
- `git status` clean after the initial commit; `git log` shows one commit.

### Deliberately not done

No application code, no database, no migration, no workflow export, no model
training, no dependency installation, no container start or stop, no change to
FlowForge or any other project, no remote repository, no secrets printed.

### Next session

Start **B01 — task runner, `doctor`, repository skeleton**. Before B02, clear
BLK-001 (disk) and decide BLK-003 (TLS trust).
