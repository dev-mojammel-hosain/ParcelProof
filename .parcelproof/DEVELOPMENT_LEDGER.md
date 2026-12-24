# DEVELOPMENT LEDGER — ParcelProof

Append-only record of every batch attempt. A row changes to `PASS` only when
the evidence column names a command, a date and an observed result.

Legend: `PENDING` · `IN_PROGRESS` · `BLOCKED` · `PASS` · `FAIL`

## Batch ledger

| Batch | Name | WP | Tests | Status | Evidence |
|---|---|---|---|---|---|
| B00 | Project initialization and readiness audit | P01 | — | **PASS** | E-001 |
| B01 | Task runner, `doctor`, repository skeleton | W01 | — | **PASS** | E-002 |
| B02 | Compose topology, PostgreSQL 18.7, five identities | W01 | — | **PASS** | E-003 |
| B03 | API skeleton, health, error envelope, OpenAPI export | W01 | — | **PASS** | E-005 |
| B04 | Data model, migrations, invariants and indexes | W01 | — | **PASS** | E-006 |
| B05 | Sessions, roles, CSRF, seeded identities, service scopes | W01 | part of T17 | **PASS** | E-007 |
| B06 | Gateway, local TLS, single origin | W01 | — | PENDING | — |
| B07 | n8n 3.7.6 + runners, hardening, egress probe | W01 | part of T17 | PENDING | — |
| B08 | Fixture builder and dataset manifest | W01 | — | PENDING | — |
| B09 | Import staging, CSV validation, row outcomes, resume | W02 | T01 | PENDING | — |
| B10 | Source events, heads, conflicts, idempotent deliveries | W02 | T02 | PENDING | — |
| B11 | Matching, case creation, unmatched search | W02 | T03 | PENDING | — |
| B12 | Agreements and deterministic reconciliation | W03 | T04 | PENDING | — |
| B13 | Revision policy, invalidation, guarded decisions | W03 | T05 | PENDING | — |
| B14 | WF01 + WF02 and internal job endpoints | W02 | T01–T03 | PENDING | — |
| B15 | Message intake, normalization, inference service, fallback | W04 | part of T06 | PENDING | — |
| B16 | Dataset protocol, baselines, locked evaluation report | W04 | T06, T16 | PENDING | — |
| B17 | WF03 triage, manual queue, analyst correction | W04 | T06 | PENDING | — |
| B18 | Desk shell, queue, filters, ageing, stale indicator | W05 | T07 | PENDING | — |
| B19 | Case detail, citations, revision highlight | W05 | T07 | PENDING | — |
| B20 | Drafts: template, freeze, citations, replacement | W05 | T08 | PENDING | — |
| B21 | Review inbox: decisions, expiry, stale tab, roles | W05 | T09 | PENDING | — |
| B22 | WF04 simulated dispatch and receipt ledger | W06 | T10 | PENDING | — |
| B23 | WF05 recovery, WF06 failure reporting, replay | W06 | T11 | PENDING | — |
| B24 | Health summary, exports, redaction, retention | W06 | T12 | PENDING | — |
| B25 | Paired replay harness and planted-fault detection | W07 | T13 | PENDING | — |
| B26 | Concurrency, race and restart reconciliation suite | W07 | T13, T14 | PENDING | — |
| B27 | Performance workload harness and reports | W07 | T15 | PENDING | — |
| B28 | Security and privacy suite with marker scans | W07 | T17 | PENDING | — |
| B29 | Metrics counters and optional monitoring profile | W07 | part of T15 | PENDING | — |
| B30 | Handover: clean install, restore, manifest, walkthrough | W08 | T18 | PENDING | — |

## Evidence register

### E-001 · B00 — Project initialization and readiness audit

- **Date:** 2026-12-24
- **Revision:** initial commit on `main` (see `git log --oneline`)
- **Commands run:**
  - specification read (four documents, complete)
  - host inventory: `git --version`, `node --version`, `npm --version`,
    `python --version`, `pip --version`, `docker --version`,
    `docker compose version`, `docker info`, `docker ps -a`,
    `docker network ls`, `docker volume ls`, `Get-NetTCPConnection`,
    `Get-CimInstance Win32_OperatingSystem`, `Get-PSDrive`
  - version research against PyPI, npm, Docker Hub, PostgreSQL, Node.js and
    n8n documentation
- **Observed:** see `docs/ENVIRONMENT_AUDIT.md` for the full table.
- **Files created:** `AGENTS.md`, `README.md`, `.gitignore`, `.gitattributes`,
  `.parcelproof/{PROJECT_STATE,DEVELOPMENT_LEDGER,DECISIONS,BLOCKERS,SESSION_LOG}.md`,
  `docs/{DEVELOPMENT_PLAN,ENVIRONMENT_AUDIT,ARCHITECTURE_REVIEW,REQUIREMENTS_TRACEABILITY}.md`
- **Not done, by instruction:** no application logic, no workflows, no model
  training, no dependency installation, no container start, no remote.
- **Result:** PASS — baseline documentation exists and is committed locally.

### E-002 · B01 — Task runner, `doctor`, repository skeleton

- **Date:** 2026-12-24
- **Revision:** B01 commit on `main` (see `git log --oneline`)
- **Commands run and exit codes:**
  - `npm run doctor` → **0** (10 pass, 2 warn, 0 fail, 1 info)
  - `npm run doctor -- --json` → **0** (JSON after the npm banner)
  - `npm run --silent doctor -- --json` → **0** (parses: schemaVersion 1, batch B01)
  - `npm run --silent doctor -- --json --out evidence/runs/2026-12-24-b01-doctor.json` → **0**
  - `node scripts/task.mjs not-a-real-task` → **2** (unknown task + usage)
  - `node scripts/task.mjs up` → **2** (not implemented, batch B02)
  - `npm run --silent up` → **2**; `npm run --silent check` → **2** (batch B03)
  - `npm run test:b01` → **0** (47 tests, 47 pass, 0 fail, 0 skipped)
  - `node scripts/task.mjs help` → **0**; no arguments → **2**
- **Red phase:** 29 tests, 1 pass, 28 fail before implementation; 47/47 after.
- **Observed:** `C:` 17.45 GiB free → `storage` warn against the 20 GiB B02/B07
  readiness target while passing the 10 GiB B01 failure rule. Ports 8443, 5678
  and 5432 free. Five FlowForge containers seen and left untouched. 15 secrets
  listed as absent, presence flags only, no value field.
- **Files created:** `package.json`, `.editorconfig`, `.env.example`,
  `scripts/task.mjs`, `scripts/lib/{commands,env-file,probe,doctor-core}.mjs`,
  `scripts/tasks/doctor.mjs`, `tests/b01/{dispatcher,doctor-core,doctor-cli,env-example}.test.mjs`,
  `tests/b01/helpers/snapshot.mjs`,
  `evidence/runs/2026-12-24-b01-{doctor.json,exit-codes.md,tests.tap}`.
- **Not done, by instruction:** no dependency install, no image pull, no
  container start, no n8n workflow, no change to FlowForge or the frozen specs.
- **Result:** PASS — all five B01 acceptance criteria verified with recorded output.

### E-003 · B02 — Compose topology, PostgreSQL 18.7 and five identities

- **Date:** 2026-12-24
- **Revision:** B02 commit on `main` (see `git log --oneline`)
- **Pre-flight:** `npm run doctor` **0** · `doctor --json` **0** (`C:` 18.77 GiB, `warn`) ·
  `npm run test:b01` **0** · Docker 29.10.2 · Compose 5.8.1
- **Image:** `postgres:18.7@sha256:5bf055c7…` re-verified against Docker Hub, pulled
  by digest (**exit 0**), `PGDATA=/var/lib/postgresql/18/docker`,
  `VOLUME /var/lib/postgresql`.
- **Topology:** project `parcelproof`; container `parcelproof-db`; network
  `parcelproof_internal` (`internal: true`); volume `parcelproof_pgdata` at
  `/var/lib/postgresql`; **no published host port**; memory limit 1536 MB;
  healthcheck `pg_isready`.
- **Identities:** `parcelproof_owner`, `parcelproof_migrator`, `parcelproof_app`,
  `parcelproof_maint`, `n8n_owner` — all NOSUPERUSER, NOCREATEDB, NOCREATEROLE,
  login only. Migrator holds owner membership `WITH INHERIT FALSE` (set, not inherited).
- **Databases:** `parcelproof` (owner `parcelproof_owner`, UTF8), `n8n`
  (owner `n8n_owner`, UTF8); `PUBLIC` has no CONNECT on either.
- **Permissions verified (positive and negative):** app can SELECT/INSERT/UPDATE
  the fixture, cannot DELETE/ALTER/DROP/CREATE; maint can SELECT, cannot DELETE;
  migrator cannot CREATE without `SET ROLE`, can create as owner; cross-database
  connections denied in all three directions; wrong password rejected.
- **Fixture caveat:** denial tests use representative table `app.b02_probe_audit`
  created by the real migrator in the real `app` schema. **Re-verify the same
  assertions against the real `audit`, `source_events` and `receipts` tables in B04.**
- **Repeatability:** first `up` initialised an empty volume; re-running both init
  scripts exited 0 with unchanged role state; `docker restart` preserved rows and
  roles. The volume was not deleted (prohibited).
- **Isolation:** 5 FlowForge containers, 3 volumes and 2 networks untouched; only
  `postgres:18.7` pulled.
- **Storage:** 18.77 GiB at session start → **18.73 GiB** after `up` (above the
  15 GiB floor).
- **Tests:** `tests/b01` **45/45**, `tests/b02` **49/49**, both exit **0**, 0 skipped.
- **Files created:** `infra/compose/compose.yaml`, `infra/postgres/init/01-roles.sql`,
  `02-databases.sql`, `scripts/lib/{compose,storage-policy,db-probe}.mjs`,
  `scripts/tasks/{up,down,init-env}.mjs`,
  `tests/b02/{storage-policy,init-env,compose-guard,doctor-db,live-db}.test.mjs`,
  `tests/b02/helpers/db.mjs`,
  `evidence/runs/2026-12-24-b02-{evidence.md,doctor-after.json,doctor-db.json,tests-b01.tap,tests-b02.tap}`.
- **Not done, by instruction:** no B03, no n8n workflow, no prune, no relocation,
  no change to FlowForge or the frozen specs, no remote push.
- **Result:** PASS.

### E-004 · INFRA — Docker Desktop storage migrated from `C:` to `D:\DockerData`

- **Date:** 2026-12-24
- **Type:** infrastructure maintenance, not a batch (no batch status changes)
- **Mechanism:** Docker Desktop 4.103.0 → Settings → Resources → Advanced →
  Disk image location (operator GUI); no registry edit, junction, symlink,
  WSL unregister or manual VHDX move.
- **Backup (retained):** `D:\DockerBackup\20261224-191441` —
  `docker_data.vhdx` 11,582,570,496 bytes, SHA-256
  `5FB35A7B3050BB7F9EED97870F99EDFB9CF1ED69BC3592ABB79CB8D47A80BCAB` (source
  and copy matched), plus logical dumps and `RESTORE.md`.
- **Active disk now:** `D:\DockerData\DockerDesktopWSL\disk\docker_data.vhdx`
  (10.832 GiB); distro `ext4.vhdx` on `D:`; WSL registry `BasePath` and
  `CustomWslDistroDir` both point at `D:\DockerData\DockerDesktopWSL`.
- **Old location:** `C:\Users\jisan\AppData\Local\Docker\wsl` has **0 files**
  (empty `disk` folder); `docker_data.vhdx` on `C:` no longer exists.
- **Storage:** `C:` 18.69 → **29.59 GiB free (+10.90 GiB reclaimed)**;
  `D:` 740.86 → **729.94 GiB**.
- **Inventory:** 6 containers, 13 images, 6 networks, 4 volumes — no differences
  before/after (`Compare-Object` empty).
- **Data:** FlowForge 102 user tables / 24 live rows / 5 databases; volume
  `supabase_db_FlowForge` keeps its 2026-12-17 creation date. ParcelProof: two
  databases, five identities, schema `app` owned by `parcelproof_owner`,
  migrator `inherit_option=false`.
- **Restart persistence:** marker row in `app.migration_probe` survived a full
  Docker Desktop stop/start; FlowForge counts unchanged; disk still on `D:`.
  Marker table dropped afterwards.
- **Config:** `PARCELPROOF_DOCKER_DRIVE=D:` in `.env` (git-ignored) and
  documented in `.env.example`; `probe.mjs` and `up.mjs` now merge `.env` under
  the process environment so the override is honoured.
- **Commands:** `doctor` **0** (12 pass, 0 warn, 0 fail; `D:` 729.93 GiB,
  status `pass`; B02/B07 `preferred`) · `doctor --db` **0** (16 pass) ·
  `test:b01` **0** (45/45) · `test:b02` **0** (54/54) · `up --dry-run` **0**.
- **Remaining Docker storage on `C:`:** Docker Desktop app 3,344 MB,
  `~/.docker/cli-plugins` 702 MB (tooling), logs 22 MB, settings 0.7 MB — no
  images, containers, volumes or build cache remain.
- **Result:** PASS. BLK-001 fully resolved; WCH-006 closed; WCH-008 opened
  (data disk now on an HDD).

### E-005 · B03 — API skeleton, health, error envelope, OpenAPI export

- **Date:** 2026-12-24 · **Batch:** B03 (W01) · **Result:** **PASS**
- **Depends on:** B02 (E-003). **Spec:** TDD §1.2/§5/§9, SAD §2, D-020, M-20.
- **Test-first:** the built image failed collection with
  `ModuleNotFoundError: No module named 'app.config'` (exit 4) before any
  implementation existed; the same suite then reported 83 passed.
- **Built:** `services/api` (config, main factory, health, errors, db engine,
  trace, logging, contract exporter, 8 test modules), `infra/api/Dockerfile`
  (`base` + `test`, digest-pinned `python:3.13-slim@sha256:8ecf205d…`, non-root
  10001), compose `api` + `api-test`, `contracts/openapi.json`,
  `contracts/reason-codes.json`, `scripts/tasks/check.mjs`, `tests/b03/*`.
- **Endpoint behaviour:** live 200 always; ready 200 with the database; ready
  503 `DEPENDENCY_UNAVAILABLE` when the database is stopped (verified with the
  real container stopped and restarted); ready 503 `SCHEMA_REVISION_MISMATCH`
  when `PARCELPROOF_EXPECTED_SCHEMA_REVISION` cannot match.
- **Error envelope:** `{code,message,trace_id}` for 400/401/403/404/405/409/410/
  413/415/422/500/503; 422 adds `errors[]` with the input stripped; 500 leaks
  nothing; `X-Trace-ID` on every response and equal to the body's trace ID.
- **Logging:** one JSON line per request, `uvicorn.access` disabled so no client
  address is written, redaction applied to message and extras (7 patterns).
- **Commands:** `npm run check` **0** (ruff clean, 81 passed + 2 contract
  passed) · full pytest **0** (83 passed) · `pytest -m live_db` **0** (3 passed) ·
  `test:b01` **0** (45/45) · `test:b02` **0** (54/54) · `test:b03` **0** (41/41) ·
  `check -- --contract` **0** · `doctor --db` **0** (16 pass).
- **Resources:** images 257 MB (local) / 315 MB (test); container 57 MiB of a
  512 MiB limit; Docker data disk 10.832 → 11.363 GiB; `C:` unchanged (29.57 GiB).
- **Records:** D-036 … D-040; DEVELOPMENT_PLAN B03 → PASS; ARCHITECTURE_REVIEW
  M-20 partially closed; B01 dispatcher test updated because `check` moved from
  deferred to implemented.
- **Evidence:** `evidence/runs/2026-12-24-b03-evidence.md`,
  `...-b03-check.txt`, `...-b03-pytest.txt`, `...-b03-tests-b0{1,2,3}.tap`,
  `...-b03-doctor-db.json`.

### E-006 · B04 — Data model, migrations, invariants and indexes

- **Date:** 2026-12-24 · **Batch:** B04 (W01) · **Result:** **PASS**
- **Depends on:** B03 (E-005). **Spec:** TDD §3, §4, §7; D-012…D-017; M-04, M-07.
- **Migration revision:** `bcf44cc3e960` (single head, `down_revision = None`).
- **Built:** `services/api/app/db/base.py`, `app/db/models/{identity,sources,evidence,cases,messaging,ops}.py`
  (28 tables), `alembic.ini`, `alembic/env.py`, `alembic/versions/bcf44cc3e960_initial_schema.py`,
  `scripts/tasks/migrate.mjs`, compose `api-migrate` (profile `tools`),
  `tests/{db_support,test_schema_invariants,test_db_permissions}.py`, `tests/b04/*`, `docs/DATA_MODEL.md`.
- **Inventory:** 29 tables (28 + `alembic_version`), 57 foreign keys, 103 checks,
  27 uniques, 1 exclusion constraint, 80 indexes of which 11 are partial.
- **Defects found by running:** a clean install created nothing (`CREATE SCHEMA`
  sat in a discarded implicit transaction) and a fresh database had no grants
  (B02's default privileges are per-database). Both fixed inside the migration
  environment and recorded as D-044.
- **Commands:** `npm run migrate` **0** · `npm run migrate -- --check` **0** ·
  `npm run check` **0** (ruff clean; 143 + 2 passed) · pytest **145 passed** ·
  `test:b01` **0** (45/45) · `test:b02` **0** (54/54) · `test:b03` **0** (41/41) ·
  `test:b04` **0** (25/25).
- **Clean install:** empty database → `upgrade head` → 29 tables; second run
  changes nothing; `downgrade base` → 0 business tables; re-upgrade → 29.
- **B02 carry-forward closed:** denials re-asserted on the real `audit`,
  `source_events` and `receipts` tables, each preceded by a `to_regclass` check so
  a denial cannot be a missing relation; `n8n_owner` refused at CONNECT.
- **Readiness (D-039):** 200 with matching revision, 503 `SCHEMA_REVISION_MISMATCH`
  when the revision is absent or wrong, liveness unaffected.
- **Disposable databases created and dropped:** `parcelproof_b04_gen`,
  `parcelproof_b04_clean`, `parcelproof_b04_empty`. `pg_database` now lists only
  `n8n`, `parcelproof`, `postgres`.
- **Records:** D-041 … D-044; DEVELOPMENT_PLAN B04 → PASS; ARCHITECTURE_REVIEW
  M-04 and M-07 closed; `docs/DATA_MODEL.md` added.
- **Test updates outside the batch:** `tests/b01/dispatcher.test.mjs` (`migrate`
  implemented) and one B03 readiness test tightened from "unenforced" to
  "enforced".
- **Evidence:** `evidence/runs/2026-12-24-b04-evidence.md`, `-b04-alembic-history.txt`,
  `-b04-schema-ddl.txt`, `-b04-inventory.txt`, `-b04-pytest.txt`,
  `-b04-tests-b0{1,2,3,4}.tap`.

### E-007 · B05 — Authentication, authorization, CSRF, seeding, service scopes

- **Date:** 2026-12-24
- **Revision:** worktree based on `d258fd6` (B04); commit recorded in `git log`
- **Status:** PASS
- **Preflight (all re-run before touching code):** `doctor` 0, `doctor --db` 0,
  `migrate -- --check` 0 (`head=bcf44cc3e960 applied=bcf44cc3e960`), `test:b01`
  45/45, `test:b02` 54/54, `test:b03` 41/41, `test:b04` 25/25, `check` 0,
  readiness 200.
- **Commands run:**
  - `npm run check` → `ruff check` pass, `ruff format --check` pass,
    `pytest` **232 passed, 2 deselected**, `contract diff` **2 passed**
  - `npm run check -- services/api/tests/test_{auth_login,auth_session,auth_csrf,auth_throttle,authz_matrix,service_auth,seed}.py`
    → 89 tests
  - `npm run test:b01` 45/45 · `test:b02` 54/54 · `test:b03` 41/41 ·
    `test:b04` 25/25 · `test:b05` 5/5
  - `npm run migrate` → `updated PARCELPROOF_EXPECTED_SCHEMA_REVISION=9a1c4f7b2d30`
  - `npm run seed` twice → 4 users, 4 memberships, 1 merchant, 1 credential both times
  - `npm run seed -- --check` → every identity `membership=active
    password_matches_env=true`
  - `python -m app.tools.auth_smoke http://api:8000` → **failures=0** (7 probes)
  - `docker exec parcelproof-db psql …` → revision `9a1c4f7b2d30`, five
    `source_credentials` CHECK constraints, empty-allowlist insert rejected
    (`ck_source_credentials_scope_not_empty`)
- **Observed schema change:** one revision, `9a1c4f7b2d30`, no new table;
  `source_credentials` gains `kind`, `allowed_operations`, a nullable `courier_id`
  and four CHECKs. Downgrade was exercised for real (`downgrade bcf44cc3e960`,
  then `upgrade`), which is why the revision id changed to a hex form after the
  first attempt: the B04 contract asserts `^[0-9a-z]+$` and the readable
  `0002_service_scopes` id broke it. The repository convention won over the nicer
  name.
- **Acceptance scenarios 01–30:** all covered by named tests; the mapping is in
  `docs/REQUIREMENTS_TRACEABILITY.md`.
- **Records:** D-045 … D-048; DEVELOPMENT_PLAN B05 → PASS; `docs/AUTH.md` added;
  `docs/DATA_MODEL.md` revision and credential row updated.
- **Test updates outside the batch:** `tests/b01/dispatcher.test.mjs` (`seed` left
  the deferred list, plus an "implemented" assertion like `check` and `migrate`).
  No other batch's test was changed.
- **Evidence files:** `evidence/runs/2026-12-24-b05-evidence.md`,
  `-b05-pytest.txt`, `-b05-tests-b0{1,2,3,4,5}.tap`, `-b05-constraints.txt`,
  `-b05-smoke.txt`, `-b05-inventory.txt`.

## Failed attempts

| Date | Batch | What failed | Kept because |
|---|---|---|---|
| — | — | none | — |
