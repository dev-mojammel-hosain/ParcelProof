# DECISIONS — ParcelProof

Architecture decision records. Status is `Accepted` (binding for the next
batch), `Proposed` (needs the named verification before it binds) or
`Superseded`.

Format: **Context → Decision → Consequences → Revisit when**.

---

## D-001 · Specs are immutable; ParcelProof is the working name

- **Status:** Accepted (P01)
- **Context:** The four root documents are titled "Courier Dispute Desk". The
  project, repository and deliverables are named ParcelProof. The zip contains
  the same four files under the older name with identical byte sizes.
- **Decision:** Treat the documents as frozen baseline D01 and never edit them.
  Use "ParcelProof" for the repository, images, databases, volumes and
  deliverables. Note the alias in `README.md` and `AGENTS.md`.
- **Consequences:** No wording drift between spec and repo; readers must know
  both names. The zip and PDF stay as shipped duplicates.
- **Revisit:** If the specification set is reissued as v1.1 with the new name.

## D-002 · n8n 3.7.6 with an external task runner container

- **Status:** Accepted (P01) — requires SAD/TDD note in B07
- **Context:** The TDD was written against n8n 1.x-era behaviour. Current stable
  is **3.7.6** (Docker Hub digest `sha256:159f0a34…`). n8n 3.0 requires Docker
  deployment (npm/npx removed), replaced Activate/Deactivate with
  Publish/Unpublish, removed the Start node, and **deprecated internal task
  runners**; the Code node runs in a separate `n8nio/runners` process.
- **Decision:** Pin `n8nio/n8n:3.7.6` and `n8nio/runners:3.7.6` by digest, run
  runners in external mode with `N8N_RUNNERS_AUTH_TOKEN`, and set
  `N8N_RUNNERS_MODE=external`. Add the runners container to the Compose
  topology (blocker BLK-005).
- **Consequences:** One more container and secret. Workflows must use
  Publish/Unpublish and Execute Workflow Trigger (never the removed Start
  node). `N8N_RUNNERS_TASK_TIMEOUT` defaults to 60 s and must be raised only if
  a Code node needs it.
- **Revisit:** When n8n removes internal mode entirely, or a 4.x release
  changes the runner contract.

## D-003 · PostgreSQL 18.7

- **Status:** Accepted (P01)
- **Context:** PostgreSQL 19.0 shipped 2026-11-19. n8n documents support for
  the latest two maintained majors plus one compatibility major: **17, 18**,
  with 16 until 19.1.
- **Decision:** Pin `postgres:18.7` (digest `sha256:5bf055c7…`) for both the
  application database and the n8n database.
- **Consequences:** 18.x is supported by n8n today and until at least 2030.
  PG 19 is deliberately not chosen because n8n does not list it as supported.
- **Revisit:** When n8n lists 19 as supported, or when a feature (for example
  `SKIP LOCKED` improvements) justifies a major upgrade.

## D-004 · Python 3.13-slim for the API image

- **Status:** Accepted (P01)
- **Context:** The host has Python 3.14.4. FastAPI 0.168.4 and SQLAlchemy
  2.1.10 require ≥ 3.11; scikit-learn 1.10.0 requires ≥ 3.12 and lists 3.14.
  The host interpreter is not the runtime interpreter.
- **Decision:** Pin the API image to `python:3.13-slim` (digest
  `sha256:8ecf205d…`). Host Python is used only for optional tooling and never
  for application code.
- **Consequences:** Broader wheel coverage for the scientific stack, and a
  single interpreter for the app, tests and inference module. Two Python
  versions exist on the machine; all Python commands run through the container.
- **Revisit:** After the full dependency set installs cleanly on 3.14 in a
  throwaway build.

## D-005 · Node 24 LTS for the desk toolchain

- **Status:** Accepted (P01)
- **Context:** Node 26 is the newest LTS; the host runs **24.21.0** (Krypton
  LTS). Vite 8 needs `^20.19 || >=22.12`; Vitest 5 needs `^22.12 || ^24 || >=26`;
  Playwright needs ≥ 20.
- **Decision:** Pin `node:24-trixie-slim` (digest `sha256:fc3d17e5…`) for the
  desk build image and keep the host on Node 24.
- **Consequences:** Host and container agree; no second toolchain. Node 24 is
  supported until 2028.
- **Revisit:** When Node 26 becomes the host default or a dependency drops 24.

## D-006 · TypeScript 5.9.3, not 7.x

- **Status:** Accepted (P01)
- **Context:** npm `typescript@latest` is **7.1.2** (the native compiler), but
  `typescript-eslint@8.77.0` declares peer `typescript >=4.8.4 <6.1.0`.
- **Decision:** Pin TypeScript **5.9.3** (latest 5.x) until the lint toolchain
  supports 7.x.
- **Consequences:** Linting works today; the native compiler's speed is not
  available yet.
- **Revisit:** When `typescript-eslint` widens its peer range to 7.x, or ESLint
  is replaced.

## D-007 · The task runner is Node, not make

- **Status:** Accepted (P01)
- **Context:** The TDD requires "one cross-platform task runner" with
  `doctor, up, migrate, seed, workflows, check, demo, backup, restore-check`.
  The host has no `make`, no `task`, and PowerShell 5.1 (not 7).
- **Decision:** Implement `scripts/task.mjs` (Node ESM, no dependencies beyond
  Node built-ins) and expose it through root `package.json` scripts.
- **Consequences:** One implementation for Windows and Linux; no shell dialect
  risk; `npm run <task>` and `node scripts/task.mjs <task>` both work.
- **Revisit:** If a CI runner needs a POSIX entry point, add a thin wrapper.

## D-008 · Caddy 2.11.9 as the TLS gateway

- **Status:** Proposed (P01) — confirm in B06 after BLK-003
- **Context:** SAD §2 requires "one origin over local TLS" on loopback 8443 and
  "a trusted local certificate". No `mkcert` is installed.
- **Decision:** Use `caddy:2.11.9-alpine` (digest `sha256:003a9780…`) with its
  internal CA, serving the built desk and proxying `/v1` and `/internal`
  (internal only). Export the root certificate for the host trust store.
- **Consequences:** No external ACME, no certificate files in the repo. Trusting
  the CA needs a one-time administrator action (BLK-003).
- **Revisit:** If the local CA cannot be trusted, switch to nginx plus an
  openssl-generated certificate and document the browser warning.

## D-009 · Two networks: `edge` and `internal`

- **Status:** Accepted (P01)
- **Context:** SAD §2 requires database access and internal endpoints off
  public interfaces and "an explicit outbound deny policy for test execution".
  A single `internal: true` network would also block the host from reaching the
  gateway.
- **Decision:** `parcelproof_edge` (gateway only, published on 127.0.0.1:8443)
  and `parcelproof_internal` (`internal: true`, holds api, db, n8n, runners,
  gateway). The test profile uses a throwaway internal-only project and an
  egress probe that must fail before any replay.
- **Consequences:** No container on the internal network can reach the
  internet; the host reaches only the gateway. Build steps that need packages
  run at image build time, not at runtime.
- **Revisit:** If a build-time dependency must be fetched at run time.

## D-010 · n8n SSRF protection enabled with a hostname allowlist

- **Status:** Proposed (P01) — verify in B07
- **Context:** n8n ≥ 2.12 offers `N8N_SSRF_PROTECTION_ENABLED`, off by default.
  When on, it blocks RFC 1918 ranges — which includes every Docker service
  address — unless allowlisted by hostname or IP range.
- **Decision:** Enable it and allowlist the API service hostname
  (`N8N_SSRF_ALLOWED_HOSTNAMES=api`), so n8n can call FastAPI and nothing else.
- **Consequences:** Defence in depth in addition to the internal network. A new
  internal dependency needs an explicit allowlist entry.
- **Revisit:** If a node type cannot honour the allowlist, document the gap and
  rely on network isolation alone.

## D-011 · The application database is the diagnostic record, not n8n

- **Status:** Accepted (P01)
- **Context:** TDD §9 requires `EXECUTIONS_DATA_SAVE_ON_SUCCESS=none` and
  `EXECUTIONS_DATA_SAVE_ON_ERROR=none`, while the PRD wants failed jobs,
  retries and recovery history visible to the lead and maintainer.
- **Decision:** `jobs`, `incidents`, `audit` and `commands` are the system of
  record. n8n stores no execution payloads. WF06 is verified against a real
  failure with execution saving disabled (watch item WCH-003).
- **Consequences:** No buyer text or payloads leak into n8n's database. Debugging
  happens through the desk's health view and the API.
- **Revisit:** If WF06 cannot report enough context with execution saving off.

## D-012 · Five database identities

- **Status:** Accepted (P01)
- **Context:** SAD §2 requires a dedicated migration identity and runtime roles
  that do not own tables; SAD §5 requires a separate maintenance identity for
  retention; TDD §3 requires immutable history for the runtime role.
- **Decision:** Provision `parcelproof_owner` (DDL, owns schema),
  `parcelproof_migrator` (Alembic), `parcelproof_app` (DML only, no DELETE on
  audit/source events/receipts), `parcelproof_maint` (retention purge, logged),
  `n8n_owner` (owns the separate `n8n` database). No role is a superuser.
- **Consequences:** Five credentials to generate locally and keep out of git.
  Retention cannot be done by the application role, which is the point.
- **Revisit:** If a single-role setup is needed for a clean-install rehearsal,
  provide it only as a documented test variant.

## D-013 · Money and time representation

- **Status:** Accepted (P01)
- **Context:** TDD §1.2 and §2 require integer minor units, UTC with offsets,
  and rejection of non-ASCII numeric forms.
- **Decision:** Store money as `bigint` minor units; parse CSV money cells as
  ASCII digits only; reject signs, decimals and exponents. Store `timestamptz`
  in UTC; render `Asia/Dhaka` in the UI; include UTC in exports.
- **Consequences:** No floating point in the money path anywhere, including
  metrics and templates.
- **Revisit:** Never for this product.

## D-014 · Source slot definition

- **Status:** Accepted (P01) — fills a TDD gap
- **Context:** TDD §3 and §4 say versions are compared "within the same source
  slot" and that "a delivery version never supersedes a payout version", but do
  not define the slot key. Payout rows carry `line_ref`; deliveries do not.
- **Decision:** `slot = (merchant_id, courier_id, parcel_ref, source_kind,
  line_ref_or_null)`. Order, delivery and message slots use `null`; payout
  slots use `line_ref`.
- **Consequences:** Two payout lines for one parcel are two slots — a second
  active line is therefore *not* a version conflict but an allocation problem
  (see D-016). Versions never cross slots.
- **Revisit:** If a courier export introduces another per-line dimension.

## D-015 · Courier comes from the source credential, not the file

- **Status:** Accepted (P01) — fills a TDD gap
- **Context:** R03 requires matching by merchant, courier and consignment, but
  neither CSV contract has a courier column; TDD §2 says source and merchant
  come from authenticated bindings.
- **Decision:** Bind each source credential to exactly one courier. `courier_id`
  is derived server-side and never accepted from a request body or a file.
- **Consequences:** The same `parcel_ref` imported through a credential bound to
  a different courier creates a different parcel identity and stays unmatched;
  it never mutates the original case.
- **Revisit:** When a second courier is onboarded with a verified export format.

## D-016 · Ambiguity rules

- **Status:** Accepted (P01) — fills a TDD gap
- **Context:** R03 and the PRD require "unambiguous source order" and holding
  multi-parcel payouts, but the CSV schema cannot express one payout row across
  several parcels.
- **Decision:** Block the case with a structured reason when any of these hold:
  (a) more than one active `order_ref` for a parcel → `AMBIGUOUS_ORDER`;
  (b) more than one active `line_ref` for a parcel → `AMBIGUOUS_ALLOCATION`;
  (c) one `line_ref` active for more than one parcel → `AMBIGUOUS_ALLOCATION`;
  (d) an open conflict on the parcel → `EVIDENCE_CONFLICT`.
- **Consequences:** Ambiguity is visible and resolvable, never averaged or
  guessed. Each reason needs a row in the reason-code contract.
- **Revisit:** If a verified courier format supplies allocation detail.

## D-017 · Retention boundaries

- **Status:** Accepted (P01)
- **Context:** SAD §5 sets 7 days for message text, 30 days for structured
  facts, audit and receipts, with active cases protected.
- **Decision:** Define an active case as one whose state is `WAITING`,
  `REVIEW`, `BLOCKED` or `UPDATING`, or that has an open job, draft or
  unsent action. The maintenance role purges only terminal, expired fixture
  sets, in dependency order, and writes a `retention_runs` record.
- **Consequences:** Purge never removes evidence a reviewer still needs. A
  blocked purge is surfaced to the lead.
- **Revisit:** Before any real merchant data is loaded (a pilot needs its own
  retention review per SAD §5).

## D-018 · Model suggestions are off until the benchmark passes

- **Status:** Accepted (P01)
- **Context:** PRD N04 sets macro-F1 ≥ 0.80 and dispute recall ≥ 0.90, and
  requires manual handling as the default if either target fails.
- **Decision:** Ship with `MODEL_SUGGESTIONS_ENABLED=false`. The manual triage
  path is the default and is built first (B15, B17). The benchmark (B16) is the
  only thing that may flip the flag, and the result is published either way.
- **Consequences:** No demo depends on model quality. A failed target becomes a
  documented finding, not a blocked release.
- **Revisit:** After the locked evaluation set exists and is scored.

## D-019 · Fonts and assets are self-hosted

- **Status:** Accepted (P01)
- **Context:** PRD §5 requires "a readable Bengali typeface", and the sandbox
  denies outbound network access at runtime.
- **Decision:** Bundle the Latin and Bengali font files in the desk build and
  serve them from the application origin. No Google Fonts, no CDN, no runtime
  fetch.
- **Consequences:** The font licence must be recorded in the handover package.
  The bundle grows by a few hundred kilobytes.
- **Revisit:** If a licensed Bengali typeface is required by a pilot.

## D-020 · "CI" means the local `check` task

- **Status:** Accepted (P01)
- **Context:** TDD §1.4 says "Fail CI on an unreviewed schema change", but this
  repository is local-only with no remote and no hosted CI (SOW §1).
- **Decision:** `npm run check` is the gate: lint, typecheck, OpenAPI contract
  diff against `contracts/openapi.json`, unit, contract and integration tests.
  A schema change that is not reflected in the committed contract fails the
  gate.
- **Consequences:** The same command runs on a laptop and in any future
  pipeline. Evidence is the command output captured per batch.
- **Revisit:** If the project ever gets a hosted runner.

## D-021 · Metrics profile is optional; the health view is mandatory

- **Status:** Accepted (P01)
- **Context:** SAD §2 lists Prometheus and Grafana as optional local
  containers; PRD R12 requires a health view even when the profile is off;
  TDD §10 asks for an alert when there is no successful sweep for two minutes
  and a "heartbeat monitor outside n8n".
- **Decision:** Build the health summary and counters in the API first (B24).
  Prometheus and Grafana live behind a Compose profile that stays off by
  default. The heartbeat monitor is a small host-side task
  (`node scripts/task.mjs heartbeat`) that polls `/health/summary` and exits
  non-zero on staleness; it is not an n8n workflow.
- **Consequences:** Core functionality has no monitoring dependency. T15 runs
  with the metrics profile off, matching TDD §10.
- **Revisit:** If a full dashboard is needed for the walkthrough recording.

## D-022 · Backups are local plaintext dumps with an accepted limitation

- **Status:** Accepted (P01)
- **Context:** SAD §6 requires seven daily snapshots "off the application
  volume" with key material kept separately. No KMS or backup encryption tool
  is in scope, and all data is fictional.
- **Decision:** Write `pg_dump` snapshots for both databases to a directory
  outside the repository and outside the Docker volumes, with restrictive
  permissions, and record the path in the restore runbook. Encryption at rest
  is recorded as a known limitation for the sandbox only.
- **Consequences:** A clean-install rehearsal can restore without a key
  ceremony. Any real merchant data needs a different design.
- **Revisit:** Before a pilot, per SAD §5 and §6.

## D-023 · Child workflows are bound by ID after import

- **Status:** Accepted (P01)
- **Context:** n8n 3.0 removed the Local File and URL sources from the Execute
  Sub-workflow node, so a sub-workflow reference must point at a workflow that
  exists in the instance. The TDD already says "Import WF06 and child workflows
  first. Bind internal credentials and child IDs".
- **Decision:** Commit sanitized exports plus a binding manifest that lists
  workflow name, export file, required credential names and child workflow
  slots. `npm run workflows` imports parents after children and rewrites the
  child references from the manifest.
- **Consequences:** Imports are reproducible on a fresh instance; no file paths
  or URLs appear in exports. A missing child fails the import loudly.
- **Revisit:** If n8n adds a portable sub-workflow reference.

## D-024 · Three API additions required by the PRD

- **Status:** Accepted (P01) — closes gaps found in review
- **Context:** The PRD requires things TDD §5 does not route: R03 "unmatched
  records are separately searchable", PRD §4 "keep it in Unlinked" for messages
  without a trusted order association, and R11 "show failed jobs, their last
  safe error, next retry and recovery history".
- **Decision:** Add, under `/v1` and with the same auth and envelope rules:
  `GET /unmatched` (orders, payouts, deliveries without a case),
  `GET /messages?linked=false` (unlinked message queue) and `GET /jobs`
  (lead and maintainer only; states, attempts, next due time, last safe error).
- **Consequences:** Three contract additions must be documented in
  `contracts/openapi.json` and covered by role tests. No existing contract
  changes.
- **Revisit:** If a later spec revision adds these routes with different names.

## D-025 · Review urgency is a documented, bounded rule

- **Status:** Proposed (P01) — confirm in B18 with the operator screen
- **Context:** PRD R07 asks the queue to show "review urgency" but no
  specification defines it. Inventing a score risks implying authority the
  product does not have.
- **Decision:** Compute urgency only from stored facts: `high` when a REVIEW
  case has an approved-but-undispatched action that expires within 2 hours, or
  when a case has been in REVIEW for more than 72 hours; `normal` otherwise.
  Show the reason text next to the label, never a bare colour.
- **Consequences:** Two deterministic inputs, testable without a model. The
  thresholds live in configuration and are shown in the UI.
- **Revisit:** After operator validation in a future pilot (PRD §6).

## D-026 · Doctor contract: exit codes, report schema and two storage thresholds

- **Status:** Accepted (B01)
- **Context:** B01 must produce a machine-readable report, fail on missing tools,
  occupied ports and low disk, and never print a secret. The roadmap separates
  the B01 failure rule from the B02/B07 readiness target.
- **Decision:**
  - Exit codes: `0` all checks pass (warnings allowed), `1` a check failed,
    `2` usage error, unknown task or task not implemented.
  - `schemaVersion: 1` report with a fixed top-level key order
    (`schemaVersion, batch, generatedAt, host, tools, ports, storage, docker,
    wsl, env, checks, summary, exitCode`). The core is a pure function over a
    snapshot, so failure paths are tested with simulated input.
  - Storage: **fail below 10 GiB**, **warn below 20 GiB** (the B02/B07 readiness
    target). A 17.45 GiB host therefore exits 0 with one warning.
  - Secrets: presence flags only (`present`, `source`), never a value; every
    rendered output is scrubbed for known secret values.
- **Consequences:** `npm run doctor` exits 0 on this host with two warnings
  (storage and absent `.env`). Any change to the report shape is a contract
  change and needs this file updated.
- **Revisit:** If B02 needs a stricter storage gate, or a third threshold appears.

## D-027 · B01 verification runs `node --test` with a glob

- **Status:** Accepted (B01)
- **Context:** Node 24.21 rejects a bare directory (`node --test tests/b01`
  fails to resolve the path). The glob form works.
- **Decision:** B01 tests run as `node --test "tests/b01/*.test.mjs"`, exposed as
  `npm run test:b01`. The script is batch-scoped so it does not pre-empt B03's
  `check` task, which will absorb it.
- **Consequences:** No test dependency is installed; the suite uses only
  `node:test` and `node:assert`. A future test runner can replace the script
  without touching the tests.
- **Revisit:** At B03, when `check` becomes the single gate.

## D-028 · Docker drive is assumed to be the Windows system drive

- **Status:** Accepted (B01) — **confirmed 2026-12-24**
- **Context:** The doctor must measure free space on the drive that holds the
  Docker disk image. `%APPDATA%\Docker\settings-store.json` exposes no
  data-folder or disk key on this host, so it cannot be read reliably.
- **Decision:** Default to `SystemDrive` (`C:`) and allow
  `PARCELPROOF_DOCKER_DRIVE` to override it. The report prints the drive it
  measured so the assumption is visible in every run.
- **Confirmation (2026-12-24, B02 blocker check):** the assumption is correct on
  this host. `%LOCALAPPDATA%\Docker\wsl\disk\docker_data.vhdx` (10.76 GiB) and
  `…\wsl\main\ext4.vhdx` (0.09 GiB) both sit on `C:`, and the WSL registry
  `BasePath` for `docker-desktop` is `\\?\C:\…`. Evidence:
  `evidence/runs/2026-12-24-blk001-verification.md`.
- **Consequences:** The 17.45 GiB reading is attributed to `C:` with evidence
  rather than by assumption. If the owner moves the disk image to `D:`, only the
  variable changes.
- **Revisit:** If the doctor is later taught to read the VHDX path directly, or
  the disk image moves.

## D-029 · Port availability is probed with a momentary loopback bind

- **Status:** Accepted (B01)
- **Context:** B01 must report whether 8443, 5678 and 5432 are available. No
  cross-platform, dependency-free way exists to read the socket table reliably.
- **Decision:** Bind each port exclusively on `127.0.0.1` and release it
  immediately. No listener persists and nothing is written to disk.
- **Consequences:** A port held by another process reports `available: false`
  and fails the check. The probe touches loopback only and never a public
  interface.
- **Revisit:** If a future environment forbids even a momentary bind, swap the
  probe for an OS socket-table read behind the same interface.
