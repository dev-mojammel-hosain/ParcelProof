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
| B03 | API skeleton, health, error envelope, OpenAPI export | W01 | — | PENDING | — |
| B04 | Data model, migrations, invariants and indexes | W01 | — | PENDING | — |
| B05 | Sessions, roles, CSRF, seeded identities, service scopes | W01 | part of T17 | PENDING | — |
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

## Failed attempts

| Date | Batch | What failed | Kept because |
|---|---|---|---|
| — | — | none | — |
