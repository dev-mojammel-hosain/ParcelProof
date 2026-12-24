# ARCHITECTURE REVIEW — ParcelProof

**Phase:** P01 · **Date:** 2026-12-24
**Inputs:** PRD, SAD, TDD, SOW (v1.0, 23 Dec 2026) and the host audit in
`docs/ENVIRONMENT_AUDIT.md`, cross-checked against current vendor
documentation and package registries.

**How to read this document.** Each finding has an ID, the specification it
touches, and a disposition: a decision in `.parcelproof/DECISIONS.md` or a
batch in `docs/DEVELOPMENT_PLAN.md`. Nothing here changes the frozen baseline;
it records how the implementation will resolve what the baseline leaves open.

---

## 1. Summary judgement

The specification set is coherent and unusually careful about the hard part —
what happens when evidence changes while a human is reviewing. The rules in
TDD §4 evaluate in a deterministic order, the revision model in TDD §7 makes
stale actions impossible to commit, and the failure isolation in SAD §5 is
testable.

Four things need attention before implementation drifts:

1. **The TDD describes n8n 1.x behaviour.** Current stable is n8n 3.7.6, which
   requires Docker, renamed activation to publishing, removed several legacy
   nodes, and moved Code-node execution to an external task runner container.
2. **Nine product-visible details are unspecified** (slot identity, courier
   attribution, ambiguity rules, three missing endpoints, urgency, ageing
   start, role matrix enforcement, missing tables). All are resolvable without
   new scope, but each needs a written rule.
3. **The host is one dimension short of the reference target**: 7.677 GiB of
   Docker memory against 8 GiB suggested, and 17.47 GB free on the disk that
   holds the Docker image store. Memory is workable; disk is a blocker.
4. **Three of the six measures depend on artefacts that do not exist yet**: the
   120-example locked evaluation set (N04), a second reviewer (N05 sign-off),
   and the performance baseline (N03).

None of these blocks **B01**. Two block **B02**.

---

## 2. Missing technical requirements

| ID | Gap | Spec location | Resolution |
|---|---|---|---|
| M-01 | "Source slot" is used but never defined, yet versions are compared within it and a delivery never supersedes a payout. | TDD §3, §4 | **D-014**: slot = (merchant, courier, parcel, kind, line_ref or null). |
| M-02 | Matching needs courier (R03) but neither CSV contract has a courier column. | PRD R03, TDD §2 | **D-015**: courier derived from the source credential; never from a body or file. |
| M-03 | "Unambiguous source order" and "one payout spans multiple parcels" have no detection rule, and the CSV cannot express a multi-parcel row. | PRD §4, TDD §2 | **D-016**: four named block reasons, including a shared `line_ref` across parcels. |
| M-04 | TDD §3 lists twelve relation groups but omits tables the design needs: `merchants`, `users`, `sources`/credentials, `parcels` (the row that is locked), `actions`, `incidents`, `model_registry`, `retention_runs`, and the staged-row-to-parcel link. | TDD §3 | **Closed by B04:** all 28 tables exist; each added table is justified in `docs/DATA_MODEL.md` §3. |
| M-05 | Three PRD behaviours have no route: searchable unmatched records (R03), the Unlinked message queue (PRD §4), and the failed-job list (R11). | PRD R03, §4, R11; TDD §5 | **D-024**: `GET /unmatched`, `GET /messages?linked=false`, `GET /jobs`. |
| M-06 | "Review urgency" is required in the queue but never defined. | PRD R07 | **D-025**: two deterministic rules, reason text always shown. |
| M-07 | Ageing "starts at the first unresolved divergence", but `cases` has no such column. | TDD §10, §3 | **Closed by B04:** `cases.first_divergence_at` exists; the reset rule stays with the calculation batch. |
| M-08 | Roles are named but the grant matrix is not written down. | SAD §2, §5; TDD §7 | **D-012**: owner, migrator, app, maintenance, n8n owner. |
| M-09 | "Local TLS gateway" is required but no component is named and no certificate source is specified. | SAD §2 | **D-008**: Caddy internal CA; BLK-003 for trust. |
| M-10 | "A heartbeat monitor outside n8n detects scheduler loss" is required but unowned. | TDD §10 | **D-021**: host-side `heartbeat` task polling `/health/summary`. |
| M-11 | "Explicit outbound deny policy" has no mechanism. | SAD §2 | **D-009**: `internal: true` network plus an egress probe that must fail. |
| M-12 | "Bind each service credential to allowed operations" has no matrix. | TDD §9 | **Closed by B05:** `source_credentials` carries an explicit `allowed_operations` allowlist with two CHECK constraints (non-empty, no human-only operation); scope denial is tested negatively. The table was extended rather than duplicated (D-045). |
| M-13 | The anti-CSRF token transport is not specified. | TDD §9 | **Closed by B05:** `Origin` check first, then double-submit cookie plus `X-CSRF-Token`, plus a token derived from the session so it cannot be replayed across sessions (D-046). |
| M-14 | Retention needs a precise selection rule ("expired fixture sets in dependency order"). | SAD §5 | **D-017**: active-case definition and purge order. |
| M-15 | "Pause decisions and receipt creation for its listed parcels" needs the staged rows to carry `parcel_ref` before commit. | TDD §7 | **B09**: `import_rows.parcel_ref` is populated at staging; the pause predicate reads it. |
| M-16 | Case ownership has an assign endpoint but no default or rule. | TDD §5 | **B18**: cases start unassigned; only an analyst or lead may assign; the queue filters on "unassigned". |
| M-17 | A readable Bengali typeface is required, but the runtime has no egress to fetch one. | PRD §5 | **D-019**: bundle an OFL font locally; record the licence in the handover. |
| M-18 | "Fail CI on an unreviewed schema change" assumes CI that does not exist. | TDD §1.4 | **D-020**: `npm run check` is the gate and diffs the OpenAPI contract. |
| M-19 | The n8n container list omits the task runner container that 3.x expects. | SAD §2 | **D-002**, **BLK-005**. |
| M-20 | The reason-code vocabulary is referenced by contracts but never enumerated. | TDD §1, §4 | **B03** publishes `contracts/reason-codes.json`; every blocked state maps to one code. **Partially closed:** B03 enumerates the transport error codes (13) and keeps `reason_codes` empty on purpose; the business vocabulary arrives with B12/B13 (D-037). |

## 3. Contradictions and tensions

| ID | Tension | Reading adopted |
|---|---|---|
| C-01 | TDD §6 assumes n8n 1.x semantics (Activate/Deactivate, Start node, sub-workflow from file). n8n 3.x uses Publish/Unpublish, Execute Workflow Trigger and workflow IDs. | **D-002**, **D-023**. The workflow *design* (WF01–WF06, node types, failure paths) survives unchanged; only activation wording and sub-workflow binding change. |
| C-02 | TDD §9 sets `EXECUTIONS_DATA_SAVE_ON_ERROR=none`, while TDD §6 requires a real triggered failure check and PRD R11 wants failure history. | **D-011**: the application database is the record; n8n stores nothing. Verified in **B23** (WCH-003). |
| C-03 | TDD §10 wants p95 ≤ 15 s for a correction, while WF05 sweeps only every 15 s. | The target is explicitly "with the notification path available": the webhook is the latency path, the sweep is the durability path. **B27** measures both and reports the sweep-only bound separately. |
| C-04 | TDD §10 suggests 8 GiB; the host gives Docker 7.677 GiB. | TDD permits publishing actuals: "If the actual environment differs, publish the hardware, limits and versions." **B27** records the real figures. |
| C-05 | PRD §4 grants the lead import/assign/annotate/draft rights; TDD §5 only says "validate membership". | The PRD role matrix wins. **B05** encodes it as a table-driven test. |
| C-06 | SAD §2 calls metrics "optional"; TDD §10 defines counters and alerts. | **D-021**: counters and the health view are mandatory; Prometheus and Grafana are an optional profile. |
| C-07 | SAD §3 requires an "Updating evidence" indicator; TDD §4 publishes exactly one of four states. | They are different layers: `UPDATING` is a case flag between commit and publish, not a fifth calculation result. **B13** stores it; **B18** renders it. |
| C-08 | PRD R09 says approvals expire; TDD §7 says drafts expire 24 h "including approved but undispatched actions". | One clock, started at submission, never reset by approval. **B20** encodes it; **B21** tests it. |
| C-09 | SOW W03 says T05 runs "with no dispatch", while PRD R05 asks for "no receipt". | Consistent: no dispatch exists until W06. **B13** proves rejection without a dispatch path present; **B22** re-proves it with dispatch. |
| C-10 | TDD §4 blocks on "agreement count != 1", PRD R04 asks to "explain missing, net and separately invoiced terms". | The block reason carries the count and the term mode so the UI can explain it. **B12**. |
| C-11 | PRD §2 says a finalised ৳730 line yields a ৳100 shortfall; TDD §4 says the same with 83,000 − 73,000. | Identical arithmetic; fixtures assert both the narrative and the numbers. **B08**, **B12**. |
| C-12 | SOW §2 estimates W04 at 16–24 h for language work, but the dataset does not exist and is the largest unknown. | Re-estimate after **B16** per SOW §2 ("Re-estimate after the first successful import"). |

## 4. Dependency compatibility and proposed versions

All versions were read from primary sources on 2026-12-24: PyPI JSON metadata,
the npm registry, Docker Hub tag digests, the PostgreSQL versioning policy, the
Node.js release schedule and n8n's own documentation. Digests are recorded so
the first build can pin them and the release manifest can prove them.

### 4.1 Container images

| Image | Tag | Digest (linux/amd64) | Why this version |
|---|---|---|---|
| `n8nio/n8n` | `3.7.6` | `sha256:159f0a34add1ebc16dfc788997f2c2d7efafc505527ce735564245520df7d7b4` | Current stable; 3.x is the supported line and is Docker-only |
| `n8nio/runners` | `3.7.6` | `sha256:1f05131bfb134baeb44e393528e178e5d3e85457fa1b47312c089198035f0c44` | Same release as n8n; required for external task-runner mode |
| `postgres` | `18.7` | `sha256:5bf055c7e002b432aea71501b03b09c53097f68e4456a87529efb48637fae579` | n8n supports 17 and 18; 18 is the newer supported major |
| `python` | `3.13-slim` | `sha256:8ecf205d1da0963036b80808e1d91b2a92c6eb305ecf9e663b5b4934e33d0f1f` | All pinned libraries support ≥ 3.12; 3.13 has the widest wheel coverage |
| `node` | `24-trixie-slim` | `sha256:fc3d17e5f2086c620cceb5410af6a7b1e44e6e3079865fbd991101784c896fe6` | Matches the host's Node 24 LTS; satisfies Vite 8, Vitest 5, Playwright 1.66 |
| `caddy` | `2.11.9-alpine` | `sha256:003a97808e781aa9f7e75cc2f43d34d461099031faf5e20faefb9f61126836f0` | Small static TLS terminator with an internal CA |

Deliberately **not** chosen: PostgreSQL 19 (released 2026-11-19, not in n8n's
supported list); `n8nio/n8n:latest` or `:stable` (floating tags break
reproducibility); the `n8nio/n8n` npm package (n8n 3.0 publishes no runnable
npm package).

### 4.2 Python libraries

| Package | Version | Requires Python | Note |
|---|---|---|---|
| `fastapi` | 0.168.4 | ≥ 3.11 | Classifies 3.11–3.15 |
| `pydantic` | 2.14.4 | ≥ 3.10 | v2 model semantics used throughout |
| `sqlalchemy` | 2.1.10 | ≥ 3.11 | Core + ORM, `SELECT … FOR UPDATE` and `SKIP LOCKED` |
| `alembic` | 1.20.1 | ≥ 3.10 | Migration history is part of the handover |
| `psycopg` | 3.3.11 | ≥ 3.10 | Install `psycopg[binary]`; driver for SQLAlchemy 2 |
| `uvicorn` | 0.58.0 | ≥ 3.11 | ASGI server |
| `pytest` | 9.2.0 | ≥ 3.10 | Test runner |
| `httpx` | 0.29.0 | ≥ 3.10 | ASGI transport for API tests |
| `scikit-learn` | 1.10.0 | **≥ 3.12** | Char 3–5 gram TF-IDF + logistic regression baseline |
| `numpy` | 2.5.5 | ≥ 3.12 | Transitive; pins the ≥ 3.12 floor |
| `pandas` | 3.1.2 | ≥ 3.11 | Evaluation reports only — never in the API request path |
| `ruff` | 0.17.8 | ≥ 3.7 | Lint and format |

Compatibility notes:

- The `scikit-learn` / `numpy` floor of **Python ≥ 3.12** is why 3.11 is not an
  option for the API image, even though FastAPI would accept it.
- The host's Python 3.14.4 satisfies every floor, but the container pins 3.13
  so the runtime does not depend on host upgrades (D-004).
- `pandas` stays out of the API path: CSV parsing uses the standard library
  with explicit, strict validation (TDD §2).

### 4.3 Node libraries

| Package | Version | Engines | Note |
|---|---|---|---|
| `react` / `react-dom` | 19.3.1 | — | Current major |
| `vite` | 8.4.6 | `^20.19 \|\| >=22.12` | Satisfied by Node 24 |
| `@vitejs/plugin-react` | 6.4.0 | peer `vite ^8.0.0` | Matches Vite 8 |
| `typescript` | **5.9.3** | — | **Not 7.1.2**: `typescript-eslint@8.77.0` peers `typescript >=4.8.4 <6.1.0` |
| `vitest` | 5.1.2 | `^22.12 \|\| ^24 \|\| >=26` | Satisfied by Node 24 |
| `@playwright/test` | 1.66.1 | `>=20` | Install Chromium only to limit disk |

The TypeScript pin is the one non-obvious choice: npm's `latest` tag is 7.1.2,
the native compiler, but the lint toolchain has not widened its peer range. A
lint-clean repository matters more than compiler speed for this project (D-006).

### 4.4 Runtime configuration the versions force

| Setting | Value | Reason |
|---|---|---|
| `N8N_RUNNERS_MODE` | `external` | Internal mode is deprecated from 3.0 and warns at startup |
| `N8N_RUNNERS_AUTH_TOKEN` | generated locally | Shared secret between n8n and the runner container |
| `N8N_RUNNERS_TASK_TIMEOUT` | default 60 s | Lowered in 3.0 from 300 s; raise only if a Code node needs it |
| `DB_TYPE` | `postgresdb` | The legacy SQLite driver was removed in 2.0 |
| `EXECUTIONS_DATA_SAVE_ON_SUCCESS` / `_ON_ERROR` | `none` | TDD §9 |
| `EXECUTIONS_DATA_SAVE_ON_PROGRESS` / `_MANUAL_EXECUTIONS` | `false` | TDD §9 |
| `EXECUTIONS_DATA_PRUNE` | `true` | Keeps the n8n database small |
| `GENERIC_TIMEZONE` / `TZ` | `Asia/Dhaka` | Matches the host and the UI requirement |
| `N8N_SECURE_COOKIE` | `false` for the loopback editor over HTTP | Otherwise the editor cannot set its session cookie on plain HTTP |
| `N8N_SSRF_PROTECTION_ENABLED` | `true` (proposed) | With `N8N_SSRF_ALLOWED_HOSTNAMES=api` (D-010) |
| `N8N_BLOCK_ENV_ACCESS_IN_NODE` | default `true` | Do not read env vars inside Code nodes |
| `N8N_DEFAULT_BINARY_DATA_MODE` | `filesystem` | In-memory mode was removed in 3.0 |
| `N8N_ENFORCE_SETTINGS_FILE_PERMISSIONS` | `true` | Named volume, so the permission check is safe |

## 5. Security and data integrity risks

| ID | Risk | Control | Where verified |
|---|---|---|---|
| S-01 | A container reaches the internet and leaks data or calls a real courier. | `internal: true` network; egress probe must fail; no runtime package installs. | B07, T17 |
| S-02 | n8n HTTP Request node is used to reach an unintended internal service. | SSRF protection on, hostname allowlist limited to `api`. | B07 |
| S-03 | A secret reaches git, a log, an export or a screenshot. | `.env` git-ignored; `.env.example` placeholders; n8n export scan for pinned data, credentials, URLs and auth headers; seeded-marker scan. | B07, B28 |
| S-04 | Buyer text or payloads persist in n8n's database. | Execution saving disabled; only references and reason codes cross the boundary. | B07, B23 |
| S-05 | Imported CSV or message text is treated as an instruction. | Reject formula-like identifiers; render escaped text; the model proposes a category and fields only; money comes from verified records. | B09, B15, B28 |
| S-06 | A user changes a merchant or resource ID to read another merchant's data. | Merchant derived from the session on every request; compound foreign keys; out-of-scope returns 404. | B04, B05, T17 |
| S-07 | An old tab approves a superseded draft. | Revision, expiry, distinct-reviewer and pending-state checks under a parcel lock; denial recorded in a transaction that survives the rejection. | B13, B21, B22 |
| S-08 | A retried command creates a second receipt or draft. | `Idempotency-Key` plus unique `(actor, operation, key)` with a request digest; receipt returned before any new work. | B05, B22 |
| S-09 | Retention deletes evidence a reviewer still needs. | Active-case predicate; maintenance role only; purge log. | B24 |
| S-10 | Backup files are readable by another local account. | Restrictive ACL, outside repo and volumes; encryption recorded as an accepted limitation for fictional data. | B30 |
| S-11 | The local CA private key leaks. | Lives in a Docker volume, never in the repository or an export. | B06 |
| S-12 | Seeded demo passwords are mistaken for real credentials. | **Closed by B05:** named sandbox identities, documented as sandbox-only, seeded from the git-ignored `.env`, never printed or logged, and the seeder refuses any environment but `sandbox`/`test`. | B05 |
| S-13 | Money is computed with floating point. | Integer minor units end to end; range and sign check constraints; no float in templates or metrics. | B04, B12 |
| S-14 | Login is brute-forced. | **Closed by B05:** bounded window (5 failures / 300 s → 60 s lockout) keyed by identity and caller, `429 TOO_MANY_ATTEMPTS` with the remaining seconds, failures logged without the password (D-047). | B05 |
| S-15 | The n8n editor is reachable from the network. | Published on `127.0.0.1:5678` only, on the edge network, with basic auth. | B07 |

## 6. n8n implementation limitations that shape the design

| ID | Limitation | Effect on ParcelProof |
|---|---|---|
| N-01 | n8n 3.0 requires Docker; no npm/npx install. | n8n is a Compose service, never a host tool. |
| N-02 | Internal task runner mode is deprecated and warns at startup. | A `n8nio/runners` container with an auth token (D-002). |
| N-03 | Removed nodes include Function, Item Lists (legacy), Cron, Interval, HTML Extract, Read/Write Binary File and Workflow Trigger. | WF01–WF06 use Webhook, Schedule Trigger, Execute Workflow Trigger, Execute Sub-workflow, Loop Over Items, Switch, IF, HTTP Request, Code and Error Trigger — all current. |
| N-04 | Execute Sub-workflow can no longer load a child from a local file or URL. | Children are imported first and referenced by ID from the binding manifest (D-023). |
| N-05 | Schedule Trigger supports seconds only in the range 1–59, and the durable scheduler skips missed executions by default. | WF05 runs every 15 s. After downtime, missed sweeps are *not* replayed — recovery comes from the API's pending jobs, which is the intended design. |
| N-06 | Environment access from the Code node is blocked by default. | No configuration is read inside Code nodes; everything arrives as job data. |
| N-07 | Execute Command and Local File Trigger are disabled by default. | Not used, and not enabled. |
| N-08 | Code nodes run in a sandbox with a 60 s default task timeout and an import allowlist. | No third-party packages in Code nodes; heavy work stays in FastAPI. |
| N-09 | SSRF protection blocks RFC 1918 ranges when enabled. | The API hostname must be allowlisted (D-010). |
| N-10 | Queue mode needs Redis and workers; the design does not need it. | Single n8n instance; durability comes from the database jobs, not from n8n. |
| N-11 | n8n needs a PostgreSQL role that can create its own schema objects. | Dedicated `n8n` database owned by `n8n_owner`. |
| N-12 | Error Trigger payload completeness with execution data disabled is not documented. | Explicitly verified in B23; the `incidents` table is the fallback record. |
| N-13 | n8n is under the Sustainable Use License, not OSI open source. | Fine for a local personal demonstration; a hosted or redistributed offering needs a licence review (SOW §3). |
| N-14 | The production webhook URL only exists for a published workflow; the test URL is editor-only. | Acceptance uses the production webhook of the local sandbox (TDD §6). |
| N-15 | Workflow timezone defaults to the instance timezone. | `GENERIC_TIMEZONE=Asia/Dhaka` and a matching workflow setting on WF05. |

## 7. Potential unnecessary complexity, and what to leave out

The design is already lean for what it guarantees. These are the places where
extra machinery would add cost without evidence:

| Temptation | Why not, for this baseline |
|---|---|
| Redis, Celery or a message broker | The database job table with `SKIP LOCKED` is the queue. Adding a broker creates a second source of truth for "is this job done". |
| n8n queue mode with workers | Single-instance regular mode is enough; queue mode needs Redis and adds failure modes to the very thing being tested. |
| A separate inference microservice | The model is a local function over prepared text. A container boundary adds a network hop and a second failure domain for no gain (SAD §6 revisit condition covers the opposite case). |
| Prometheus and Grafana by default | Optional profile (D-021); the health view is the product requirement. |
| A fine-tuned multilingual encoder | Needs a model download, disk and a benchmark that does not exist yet. The TF-IDF baseline is the specified comparison; revisit only if it passes N04 and the encoder is justified. |
| A custom n8n node | Not needed; HTTP Request plus the internal API covers every step. |
| Multi-tenant isolation | Single merchant by scope. Compound keys already make a second merchant safe to add later. |
| Server-side rendering for the desk | A static SPA behind the gateway meets the accessibility and freshness requirements. |
| A generic rules engine or DSL | One pure function, evaluated in the fixed order of TDD §4, is testable and auditable. |
| Auto-assignment or workload balancing | No rule in the spec; manual assignment with an "unassigned" filter is honest. |
| A vector database or embeddings store | The classifier is per-message; there is no retrieval requirement. |

One genuine simplification opportunity: **`pandas` is only needed for the
evaluation report**, so it can live in a development extra rather than the API
image, which keeps the runtime image small and the dependency surface honest.

## 8. Free, local-first implementation options

| Need | Chosen option | Licence / cost | Notes |
|---|---|---|---|
| Workflow orchestration | n8n Community Edition 3.7.6, self-hosted | Sustainable Use License, no fee | No paid project sharing, external secrets or Git environments required (SAD §2) |
| Database | PostgreSQL 18.7 | PostgreSQL licence | One instance, two databases, five roles |
| API framework | FastAPI + Pydantic v2 + SQLAlchemy 2 + Alembic | MIT / BSD | All local, no paid tier |
| Language model | TF-IDF character 3–5 grams + logistic regression (`scikit-learn`) | BSD | CPU-only, no download, reproducible seed, ships as a small artefact |
| Optional stronger model | A small multilingual encoder, only if it passes the same evaluation | Model-specific | Would need a pinned download and disk; explicitly out of the baseline |
| Synthetic data | Hand-written fixtures per TDD §2 and §8 | — | `BanglaEComIntent` remains optional and is never mixed into the held-out set |
| TLS | Caddy internal CA | Apache 2.0 | No ACME, no external DNS |
| Browser tests | Playwright with Chromium only | Apache 2.0 | One browser keeps the download small |
| Metrics (optional) | Prometheus + Grafana | Apache 2.0 / AGPL | Off by default |
| Fonts | An OFL-licensed Latin + Bengali pair, bundled | SIL OFL | No CDN at runtime (D-019) |
| Backups | `pg_dump` to a local directory | — | Plaintext for fictional data only (D-022) |

No option in this table requires a subscription, an API key, a paid model call
or a hosted account, which matches SOW §3 ("no incremental subscription fees
for the local demonstration").

## 9. Consequences for the plan

1. **B02 and B07 carry the version pins** and must record image digests in the
   release manifest.
2. **B04 must implement M-04 and M-07** — the schema additions are not optional
   decoration; three later tests depend on them.
3. **B05 must encode the PRD role matrix** (C-05) rather than a generic
   membership check.
4. **B07 must add the runners container** and verify the SSRF allowlist before
   any workflow is imported.
5. **B13 must store the `UPDATING` flag** separately from the four calculation
   states (C-07).
6. **B23 must verify WF06 with execution saving disabled** (C-02, N-12).
7. **B27 must publish the real host figures** rather than the TDD's suggested
   reference host (C-04).
8. **B30 must record the accepted limitations**: plaintext backups, solo
   reviewer, TypeScript 5.9 instead of 7.x, metrics profile off, and the n8n
   licence boundary.





