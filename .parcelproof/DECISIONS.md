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

## D-030 · Stage-specific storage readiness policy (product owner decision)

- **Status:** Accepted (2026-12-24, product owner)
- **Context:** BLK-001 blocked B02 because the single 20 GiB gate could not be
  met: the verified Docker drive `C:` had 17.45 GiB free (18.77 GiB at the B02
  session start). Yet the whole pinned image set is only **0.77 GiB** compressed
  (postgres 0.16, n8n 0.29, runners 0.18, caddy 0.02, python 0.04, node 0.08),
  so a 20 GiB gate was blocking a step that needs under 1 GiB. A flat threshold
  is also wrong in the other direction: the later image-heavy batches (B07)
  genuinely need the larger margin.
- **Decision (product owner):** adopt a **stage-specific** storage policy.

  | Free space on the verified Docker drive | Outcome |
  |---|---|
  | below **10 GiB** | hard failure — `doctor` exits 1, no batch may start |
  | **10 to < 15 GiB** | insufficient for B02 |
  | **15 to < 20 GiB** | **B02 permitted with monitoring** |
  | **20 GiB or above** | preferred readiness |

  - The existing **20 GiB requirement is retained for B07**.
  - Storage is reassessed **before each subsequent image-heavy batch**.
  - BLK-001 is cleared **specifically for B02** once the verified Docker drive
    has at least 15 GiB free.
- **Implementation:**
  - `scripts/lib/storage-policy.mjs` holds the bands and the per-batch gates as
    data, so the policy is one reviewable table.
  - The doctor keeps its existing `storage.status` unchanged (still `warn` below
    20 GiB, still `fail` below 10 GiB) and gains a **separate** `readiness`
    section with the per-batch evaluation. The global 20 GiB advisory target
    stays visible in both text and JSON. Report `schemaVersion` becomes 2.
  - `up` refuses to start below the current stage minimum (15 GiB for B02).
- **Rationale:** the gate should be proportional to what the batch actually
  consumes, and the advisory margin should stay visible without being the thing
  that stops a 0.77 GiB step. Nothing about the 20 GiB preference is weakened
  for B07.
- **Consequences:** the doctor's storage warning is **not** falsified — at
  17.45–18.77 GiB it still reports `warn` against the 20 GiB advisory and now
  reports `permitted-with-monitoring` for B02 and `insufficient` for B07.
  BLK-001 moves to the resolved table for B02 only; a watch item tracks the
  20 GiB requirement for B07.
- **Revisit:** at B07 (re-measure against 20 GiB), or immediately if free space
  on `C:` falls below 15 GiB during B02 (infrastructure expansion stops).

## D-031 · Doctor report schema v2: separate readiness and optional live-database section

- **Status:** Accepted (B02)
- **Context:** D-030 required a batch-readiness evaluation that does not alter the
  existing global storage warning, and the B02 plan requires `npm run doctor -- --db`.
- **Decision:**
  - `schemaVersion` **2**.
  - A new top-level `readiness` section holds the per-batch gates
    (`{ advisoryTargetGiB, hardFailBelowGiB, globalStatus, batches[] }`).
    `storage.status` is unchanged: still `warn` below 20 GiB and `fail` below 10.
  - `--db` adds an optional `database` section and four checks
    (`db:container`, `db:databases`, `db:roles`, `db:schema`). Without `--db` the
    report shape is byte-for-byte what it was in v1 apart from `readiness`.
  - The readiness evaluation lives in `scripts/lib/storage-policy.mjs` as a table.
- **Consequences:** two B01 tests were updated for the new schema version and key
  order; the doctor still exits 0 on this host with the storage warning visible.
  A future change to the report shape must bump `schemaVersion` again.
- **Revisit:** when a second batch gate needs a different kind of evidence.

## D-032 · Identity and grant model refined in B02

- **Status:** Accepted (B02) — refines D-012
- **Context:** D-012 named the five identities but not the exact grant mechanics.
  Two traps were found while testing: a role that inherits ownership can create
  objects it owns itself (bypassing default privileges), and a blanket DELETE
  grant would let the runtime role erase audit rows.
- **Decision:**
  - `parcelproof_migrator` is a member of `parcelproof_owner` **`WITH INHERIT
    FALSE`** (PostgreSQL 16+ per-membership option, which overrides the role
    attribute) plus `ALTER ROLE … NOINHERIT`. It must `SET ROLE parcelproof_owner`
    to create anything, so every object is owned by `parcelproof_owner` and the
    default privileges always apply.
  - `parcelproof_app` gets **SELECT, INSERT, UPDATE only** — no DELETE anywhere,
    no DDL. This is stronger than D-012's "no DELETE on audit/source events/receipts".
  - `parcelproof_maint` is read-only by default; B24 grants DELETE explicitly on
    the purgeable tables.
  - `PUBLIC` loses CONNECT on both databases; `n8n` is reachable only by its owner.
- **Consequences:** a plain migrator session is denied DDL (verified). B04 must run
  Alembic with `SET ROLE parcelproof_owner`. The app role can never delete.
- **Revisit:** if a runtime path genuinely needs DELETE, grant it on one table.

## D-033 · `up` / `down` / `init-env` safety contract

- **Status:** Accepted (B02)
- **Context:** the batch must offer safe, project-scoped lifecycle commands and
  local secret generation without putting secrets in the repository.
- **Decision:**
  - `up` refuses to run unless (a) the compose project resolves to `parcelproof`
    (declared `name:` and `COMPOSE_PROJECT_NAME` both checked), (b) the env file
    exists and all 15 secrets are non-placeholder, (c) free space meets the
    current stage floor (15 GiB for B02). `--dry-run` prints the exact command and
    executes nothing.
  - `down` never accepts `-v` / `--volumes`; `assertNoVolumeRemoval` throws if one
    is passed.
  - `init-env` writes `.env` with 15 random 32-byte base64url secrets, refuses to
    overwrite an existing file, and never prints a value.
  - The flag is `--env-path`, **not** `--env-file`: Node 24 consumes `--env-file`
    anywhere in argv before the script sees it.
- **Consequences:** `up` exits 2 on a guard failure and 1 on a failed check; the
  exit-code vocabulary from D-026 still holds.
- **Revisit:** when the stage floor moves to 20 GiB at B07.

## D-034 · postgres:18 mounts the volume at `/var/lib/postgresql`

- **Status:** Accepted (B02)
- **Context:** the `postgres:18.7` image sets `PGDATA=/var/lib/postgresql/18/docker`
  and declares `VOLUME /var/lib/postgresql`. The usual `…/data` mount would leave
  the real data directory outside the named volume.
- **Decision:** mount `parcelproof_pgdata` at `/var/lib/postgresql` and assert that
  destination in the live tests.
- **Consequences:** data survives `docker restart` (verified) and would survive
  container recreation. A future major upgrade must follow the image's own
  `pg_upgrade` guidance.
- **Revisit:** at the next PostgreSQL major version.

## D-035 · Docker Desktop storage migrated from C: to D:\DockerData

- **Status:** Accepted (2026-12-24, operator authorisation)
- **Context:** `C:` (117.87 GiB NVMe) held Docker Desktop's 10.8 GiB data disk
  and had only ~18.7 GiB free, which blocked image-heavy batches under D-030.
  `D:` (881 GiB on a 1 TB SATA HDD) had ~751 GiB free and was designated for
  development data.
- **Decision:**
  - Migrate with Docker Desktop's supported **Settings → Resources → Advanced →
    Disk image location** control (the 4.103 CLI has no equivalent command).
    No registry edit, junction, symlink, WSL unregister or manual VHDX move.
  - Target `D:\DockerData`; Docker Desktop created
    `D:\DockerData\DockerDesktopWSL\{disk\docker_data.vhdx,main\ext4.vhdx}` and
    records `CustomWslDistroDir = D:\DockerData\DockerDesktopWSL`.
  - ParcelProof sets `PARCELPROOF_DOCKER_DRIVE=D:` in `.env` (git-ignored) and
    documents it in `.env.example`; the doctor and `up` now merge `.env` under
    the process environment so the override is honoured (process env wins).
  - The 20 GiB readiness target is unchanged and now applies to `D:`.
- **Consequences:** `C:` regained 10.90 GiB; `D:` has 729.93 GiB free so both
  the B02 and B07 gates read `preferred`; BLK-001 is fully resolved. The data
  disk now sits on a **5400 rpm HDD** instead of NVMe — I/O is slower, which is
  a deliberate trade recorded as WCH-008. The pre-migration backup stays at
  `D:\DockerBackup\20261224-191441`.
## D-036 · Settings are a plain pydantic model, not `pydantic-settings`

- **Status:** Accepted (B03)
- **Context:** `pydantic-settings` would add a dependency that
  `docs/ARCHITECTURE_REVIEW.md` §4.2 does not pin. The configuration surface is
  twelve keys, all supplied by Compose from the git-ignored `.env`.
- **Decision:** `app/config.py` exposes `Settings.from_env(mapping)` returning a
  frozen `pydantic.BaseModel`. `SecretStr` holds every secret, so `repr`, logs
  and tracebacks cannot leak a value. Validation failures raise `ConfigError`
  whose message names the offending **key** and the rule, never the value;
  pydantic's own `input_value` is deliberately not printed.
- **Consequences:** No new dependency, and tests can construct settings from a
  dict without touching the process environment. A missing secret stops startup
  with one actionable line. Adding a key means editing `FIELD_KEYS` too.
- **Revisit:** If settings grow beyond ~30 keys or need layered sources.

## D-037 · The error envelope, and how far the reason-code contract goes

- **Status:** Accepted (B03) — closes part of M-20
- **Context:** TDD §5 requires "a stable code, safe explanation and trace ID" and
  ARCHITECTURE_REVIEW M-20 notes the vocabulary was never enumerated.
- **Decision:** Every error response is `{code, message, trace_id}`; a 422 adds
  `errors[]` of `{loc, type, msg}` with the submitted input stripped. Messages are
  fixed per status, so no driver text, stack trace or user value can reach a
  client. `contracts/reason-codes.json` enumerates the **transport** codes B03
  emits (12 statuses plus `SCHEMA_REVISION_MISMATCH`); `reason_codes` stays empty
  and the file says the business vocabulary arrives with the reconciliation rules.
- **Consequences:** Clients can branch on `code` today. The business reason codes
  remain an open deliverable for B12/B13, so M-20 stays partly open on purpose
  rather than being filled with invented values.
- **Revisit:** When B12/B13 define the settlement reason vocabulary.

## D-038 · All Python runs in the pinned image; `check` is the gate

- **Status:** Accepted (B03) — implements D-020 and mitigates WCH-005
- **Context:** The host has Python 3.14.4, the image pins 3.13 (D-004). AGENTS
  §4 forbids global installs, and D-020 makes `npm run check` the CI gate.
- **Decision:** Lint, format check, pytest and the contract diff all run inside
  `parcelproof-api:test` through `docker compose run`. That service is behind the
  `test` profile and mounts `services/api` and `contracts` **read-only**, so it
  always exercises the working tree. `npm run check` with no arguments runs
  everything; `--lint`, `--tests`, `--contract`, `--update` and a bare pytest
  path narrow it. `npm run check -- --contract` is the drift gate.
- **Consequences:** One interpreter for code and tests. A check costs a container
  start-up (~15 s here) rather than nothing. Tool caches are redirected to `/tmp`
  because the source mount is read-only.
- **Revisit:** If the suite grows enough to justify a long-running test service.

## D-039 · Readiness enforces a schema revision only once one is declared

- **Status:** Accepted (B03) — B04 completes it
- **Context:** SAD §2 requires readiness to fail when "the database or schema is
  unavailable". B03 ships no migrations, so a mandatory revision check would make
  a correct system report not-ready.
- **Decision:** Readiness runs two probes. The database probe is `SELECT 1` with a
  three-second connect timeout. The schema probe compares the revision in
  `app.alembic_version` (readable through B02's default privileges) with
  `PARCELPROOF_EXPECTED_SCHEMA_REVISION`. While that setting is empty the probe
  reports `not_enforced` and does not fail; once set, a mismatch returns 503
  `SCHEMA_REVISION_MISMATCH`. Failure reasons are reduced to stable slugs
  (`connection_failed`, `connection_refused`, `host_unresolved`, `timeout`).
- **Consequences:** The mechanism is tested now (via an impossible revision) and
  becomes binding when B04 sets the value. B04 must keep Alembic's version table
  in the `app` schema so the runtime identity can read it.
- **Revisit:** In B04, when the first migration lands.

## D-040 · Logs are JSON lines; uvicorn access logging is off

- **Status:** Accepted (B03)
- **Context:** TDD §9 requires redaction of bodies, cookies, tokens, names and
  addresses. uvicorn's access log prints the client address and would duplicate
  the per-request line.
- **Decision:** One JSON object per line on stdout, produced by `JsonLogFormatter`
  (`ts`, `level`, `logger`, `message`, `trace_id`, plus redacted extras). The
  trace middleware writes exactly one line per request with method, **path only**,
  status and duration — never the query string. `uvicorn.access` is disabled;
  `uvicorn.error` still propagates through the formatter. Redaction masks
  `password|secret|token|api_key|authorization|cookie|csrf…` in `key=value`,
  `key: "value"`, Bearer credentials and URL userinfo, and is applied to the
  message *and* every extra, including nested values.
- **Consequences:** Logs are machine-readable and greppable by trace ID, and a
  careless `logger.info("... %s", dsn)` cannot publish a credential. Exception
  messages are not logged verbatim (only the type), which slightly slows
  diagnosis — the trace ID bridges log, response and container.
## D-041 · One `app` schema, text-plus-CHECK vocabularies, bounded money

- **Status:** Accepted (B04)
- **Context:** TDD §3 describes twelve relation groups and M-04 adds nine tables
  the design needs. The schema has to be complete once, because later batches
  build on it. Enumerations appear in many tables and will gain values.
- **Decision:** All 28 tables live in schema `app`, owned by
  `parcelproof_owner`. Enumerations are `text` with a named `CHECK`, not
  PostgreSQL `ENUM` types. Money is `bigint` minor units with
  `>= 0 AND <= 1,000,000,000`; a difference column is bounded symmetrically.
  Constraint names follow an explicit convention so migrations, tests and this
  document can refer to them.
- **Consequences:** Adding a state is an ordinary `ALTER … DROP/ADD CONSTRAINT`
  instead of a type rewrite that would break dependent casts. No float or numeric
  ever enters the money path. A new enum value requires a migration, which is the
  review point we want.
- **Revisit:** If a vocabulary needs ordering semantics that only an enum type or
  a lookup table can express.

## D-042 · Merchant scope is a compound foreign key, not a convention

- **Status:** Accepted (B04)
- **Context:** TDD §3 requires "compound foreign keys within merchant scope".
  A child row carrying `merchant_id` plus a plain `parent_id` can still point at
  another merchant's parent; the mismatch is only caught by application code.
- **Decision:** Every merchant-scoped parent declares `UNIQUE (merchant_id, id)`,
  and every child references `(merchant_id, child_fk)` against it. The
  application therefore cannot create a cross-merchant link even if its own check
  is wrong or missing.
- **Consequences:** One extra unique index per parent table and a longer FK
  definition. Tests prove the rejection with SQLSTATE 23503 rather than relying on
  a code path. Deleting a parent now fails unless the child goes first, which is
  the intended dependency order.
- **Revisit:** If a future multi-merchant sharing feature needs cross-merchant
  reads; it would need an explicit, reviewed exception.

## D-043 · Overlapping fee agreements are prevented by an exclusion constraint

- **Status:** Accepted (B04)
- **Context:** TDD §4 says to "never choose between overlaps silently" and to
  "never activate both at the same instant for one account", but names no
  mechanism. Two agreements covering one delivery instant would make the fee
  ambiguous exactly where money is computed.
- **Decision:** `EXCLUDE USING gist (merchant_id WITH =, courier_id WITH =,
  tstzrange(effective_start, effective_end) WITH &&)`, using the `btree_gist`
  extension, which the migration installs (it is a *trusted* extension, so the
  database owner can install it). The range is half-open, matching the
  `start <= t < end` selection rule.
- **Consequences:** An overlap is rejected with SQLSTATE 23P01 before any
  calculation runs, across modes, so NET and INVOICED can never both be live.
  Corrections close a window and open a new one. The extension stays installed
  after `downgrade base`.
- **Revisit:** If a merchant legitimately needs two concurrent policies (for
  example per service level); that would require a discriminator in the exclusion.

## D-044 · Alembic owns the schema; the migration asserts privileges too

- **Status:** Accepted (B04)
- **Context:** B02 configured default privileges and the `app` schema in the
  original database only. A clean install on a new database would therefore have
  created tables that no runtime identity could use — and the first attempt at a
  clean install silently created nothing, because `CREATE SCHEMA` ran inside an
  implicit transaction that was discarded.
- **Decision:** Alembic is the single source of truth. `alembic/env.py` builds the
  URL from validated settings, runs `SET ROLE parcelproof_owner`, creates the
  `app` schema and **commits that bootstrap** before configuring the context, and
  keeps `alembic_version` in `app`. The initial revision then asserts the whole
  privilege matrix (grants, the five append-only `REVOKE UPDATE`s, no `DELETE`,
  and the default privileges for future objects) so a clean install is configured
  exactly like the original.
- **Consequences:** A fresh database needs nothing but `npm run migrate`. A
  hand-made database is unsupported. The migration is idempotent in its privilege
  section, which also makes it the repair path after a permission mistake.
- **Revisit:** If a second database (a restore target) needs the same bootstrap;
  the task already supports `--db`.

## D-045 · One credential table for machines, with the allowlist in the schema

- **Status:** Accepted (B05)
- **Context:** M-12 asks for a `service_credentials` table with an explicit
  operation allowlist. B04 had already created `source_credentials` binding a
  merchant, a source, a courier, a secret digest and a revocation time — five of
  the six things machine authentication needs. Adding a second credential table
  would have left two places to revoke, two places to audit and one of them
  unused until B09.
- **Decision:** extend `source_credentials` (revision `9a1c4f7b2d30`) instead of
  adding a table: `kind` = `source` | `automation`, `allowed_operations text[]`,
  and `courier_id` becomes nullable so an automation credential can exist while a
  source credential still must name its courier. The allowlist is enforced by
  CHECK constraints — non-empty, and never containing `draft.decide` or
  `history.export` — so a credential that could approve a draft cannot be created
  even by a code mistake.
- **Consequences:** one table answers "may this machine call this operation",
  and revocation is one `UPDATE`. The name `source_credentials` now means "the
  credentials of a machine source of calls", which is slightly wider than B04's
  reading; the table comment and `docs/AUTH.md` say so. M-12's *intent* (an
  explicit, tested allowlist) is met; its suggested *name* is not, deliberately.
- **Revisit:** If B09 needs per-courier feed credentials that differ from
  per-workflow automation credentials in more than the courier column, split on
  `kind` rather than add a table.

## D-046 · Sessions are opaque rows; CSRF is derived, not stored

- **Status:** Accepted (B05)
- **Context:** M-13 requires a token transport but does not say where the token
  lives. Storing a CSRF token per session would need another column and another
  rotation path; a pure random double-submit token would not be bound to the
  session, so a token captured from one session would work against another.
- **Decision:** the session token is 32 random bytes stored only as SHA-256, and
  the CSRF token is `HMAC-SHA256(API_CSRF_SECRET, session token)`, base64url. The
  client sends the derived value in a readable `pp_csrf` cookie and in
  `X-CSRF-Token`; the server recomputes it from the session cookie it was given.
  Rotation at login therefore rotates the CSRF token for free, with no extra
  column and no extra write.
- **Consequences:** a database copy yields no usable session and no usable CSRF
  token. The derivation depends on `API_CSRF_SECRET`, so rotating that secret
  invalidates every outstanding CSRF token (sessions survive) — acceptable, and
  documented as a deliberate effect rather than a bug.
- **Revisit:** If the desk needs several tabs with independent tokens, add an
  explicit per-session token column instead of weakening the binding.

## D-047 · Login throttling is process-local, and says so

- **Status:** Accepted (B05)
- **Context:** S-14 asks for throttling with a bounded window. The options were a
  database table, Redis (a new service), or an in-process map.
- **Decision:** an in-process map keyed by `username|client address`, bounded to
  10 000 entries, pruned on insert, with a clock that tests can drive. Five
  failures in 300 s lock the bucket for 60 s.
- **Consequences:** the guard works for the single API process the sandbox runs,
  and it survives neither a restart nor a second worker. It cannot be used to
  enumerate users, because a bucket is per identity *and* caller.
- **Revisit:** the moment the API runs more than one process or replica. The
  interface (`remaining_lockout`, `record_failure`, `clear`) is deliberately
  storage-agnostic so a shared store can replace the map without touching routes.

## D-048 · Authorization is expressed as capabilities, not roles

- **Status:** Accepted (B05)
- **Context:** PRD §4 is a matrix of roles against activities. Routes could check
  `role in {...}` directly, which spreads the table across the codebase and makes
  the next PRD revision a search-and-replace.
- **Decision:** `app/auth/policy.py` names each PRD row as a `Capability`, maps
  roles to capabilities, and denies by default for an unknown role *or* an
  unknown capability. Routes depend on `require_capability(...)`; a test compares
  the mapping against an independently transcribed copy of the PRD table, and
  another asserts that no capability exists that the PRD does not describe.
- **Consequences:** one file to review when the matrix changes; a new role gets
  nothing until someone grants it; a route cannot acquire a permission the PRD
  does not grant. Self-approval is a separate identity check, because it is not a
  role question — the same person authored and would decide.
- **Revisit:** If a capability needs to depend on the record (for example "own
  merchant only"), keep the capability check first and add the record check
  second, as `decide_policy_violation` does.


