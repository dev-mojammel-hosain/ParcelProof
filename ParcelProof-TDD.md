# Courier Dispute Desk — Technical Design Document

**TDD · Version 1.0 · 23 December 2026 · Proposed baseline**

## 1. Implementation contract

This design defines the first build and its tests. The names below describe files, commands and endpoints to implement. They are not available in an existing repository. Treat the PRD as the source for product behavior, the SAD for component boundaries and the SOW for acceptance.

### Proposed repository

| Path | Responsibility |
|---|---|
| `apps/desk/` | React, TypeScript, accessible review routes, typed API client, component and browser tests. |
| `services/api/` | FastAPI, Pydantic validation, SQLAlchemy transactions, Alembic migrations, authentication and case queries. |
| `services/api/domain/` | Pure reconciliation function, revision policy, draft lifecycle and idempotent commands. |
| `ml/` | Dataset manifest, grouped splits, normalization, training, evaluation and versioned local inference artifact. |
| `automation/n8n/` | Six sanitized workflow exports, binding manifest, node descriptions and recovery instructions. |
| `contracts/` | OpenAPI schema, JSON examples, CSV headers, reason codes, workflow schemas and compatibility checks. |
| `infra/` | Docker Compose, local TLS gateway, health checks, backup and restore scripts, optional monitoring profile. |
| `tests/` and `evidence/` | Synthetic fixtures, integration and fault tests, reproducible reports and the release manifest. |

### Build sequence and conventions

1. Pin a compatible supported Python, Node.js LTS, PostgreSQL and n8n image set during the first build. Commit lockfiles, image digests and a clean-install report. Use the same versions in CI.
2. Give the case service the only application write path. Use UTC timestamps with offsets, UUIDs for internal keys, and explicit public references for display. Store money as signed 64-bit integer minor units. Input amounts are nonnegative integers capped at 1,000,000,000 minor units per field.
3. Provide one cross-platform task runner with `doctor`, `up`, `migrate`, `seed`, `workflows`, `check`, `demo`, `backup` and `restore-check` tasks. Seed and restore tasks refuse a non-sandbox destination.
4. Begin each requirement with a failing test. Attach its passing result and fixture version to the work package. Generate the TypeScript client from the reviewed API contract. Fail CI on an unreviewed schema change.

## 2. Sources and input validation

### Exact CSV contracts

Use UTF-8, optional byte order mark, comma delimiters, a single header row and standard quoted fields. Accept LF or CRLF. Limit each file to 5 MiB and 5,000 data rows. Reject invalid encoding, duplicate or unexpected columns, malformed quoting and limit violations before writing business records.

**Order export**

```csv
event_id,order_ref,parcel_ref,buyer_ref,version,total_minor,currency
o1,O-1042,P-1042,B-40,1,150000,BDT
```

**Payout export**

```csv
event_id,line_ref,parcel_ref,version,final,paid_minor,currency
s1,L-57,P-1042,1,false,73000,BDT
s2,L-57,P-1042,2,true,73000,BDT
s3,L-57,P-1042,3,true,83000,BDT
```

For the walkthrough, import the correction `s3` separately after the draft is submitted. Lines for one parcel use the same stable line reference. Multiple active line references require manual allocation and block the calculation.

### Verified delivery event

```json
{
  "event_id": "d1", "parcel_ref": "P-1042", "version": 1,
  "kind": "partial", "partial_approved": true,
  "collected_minor": 90000, "currency": "BDT",
  "delivered_at": "2026-12-23T11:30:00+06:00"
}
```

Kinds are `full`, `partial` and `return`. Full requires the order total to equal collection. Partial collection must be strictly between zero and total. For partial approval use true for approved, false for denied and null for pending. Returns are recorded and blocked pending a separate policy. Only the delivery credential can assert collection.

### Validation and attribution

Require positive integer versions, exact `BDT` and identifier strings matching `^[A-Za-z0-9_-]{1,64}$`. Parse monetary CSV cells as ASCII integer text with no sign, decimal or exponent. Reject duplicated JSON keys and unknown fields. Reject files with formula-like identifiers. Report invalid row number and reason without echoing input. Reject a malformed file as a unit. Skip individual invalid rows in structurally valid files. Source and merchant come from authenticated bindings.

## 3. PostgreSQL model and invariants

Every business row carries `merchant_id`. Enforce compound foreign keys within merchant scope. Let **P** denote the tuple of merchant, courier and parcel reference. Each parcel has one stable internal case ID. This is a logical schema for migrations.

| Relation | Essential columns and constraints |
|---|---|
| `memberships` and `sessions` | User, merchant, role, active flag, session expiry and revocation. One active desk role per member in the demo. |
| `imports` and `import_rows` | Source, file digest, parser version, row count, status. Unique row number per import with terminal outcome, error code and event link. |
| `source_events` | Source, external ID, semantic key, source version, payload digest, normalized fields, origin, observed and received time. Unique merchant, source and external ID. |
| `evidence_heads` and `conflicts` | Current accepted event for P and source slot. Preserve disputed digest, conflicting origin, reason, resolution and superseding event. |
| `agreements` | Merchant, courier, version, mode, fee, effective start and exclusive end, policy reference. Reject invalid intervals. Never choose between overlaps silently. |
| `cases` and `calculations` | Unique P, revision, state, owner and revision time. One immutable result per case revision including event references, policy version, rule version, totals and reason. |
| `messages` and `predictions` | External message ID, verified buyer association, original and normalized text, linked case if known, model version, label, scores and reviewer correction. |
| `drafts` and `decisions` | Case revision, author, frozen body, state and expiry. One active draft per case. One terminal review decision per draft. |
| `jobs` and `receipts` | Unique job key, kind, references, attempt, due time, lease and terminal outcome. Unique receipt per action and per case revision for the inquiry type. |
| `commands` and `audit` | Unique actor, operation and idempotency key with request digest and result reference. Ordered audit ID, time, actor, action, reason, correlation ID and revision. |

**Indexes.** Add merchant/state/age and exact parcel lookups, unique event identity, pending job due time, leased job expiry and case/audit sequence. Use partial unique indexes for active drafts. Keep raw message text out of immutable events and result snapshots so retention can erase it independently.

## 4. Evidence and settlement algorithm

Invalid rows stop at validation. Valid rows resolve as accepted, duplicate, historical or conflicting. A repeated event ID with the same content is a duplicate. Conflicting use of that ID is quarantined and blocks affected known parcels. A lower source version is historical. Equal version with equal normalized facts is also a duplicate even under another ID. Equal version with different facts is a conflict. A higher trusted version replaces the head. An open conflict still requires resolution.

Compare content after canonical parsing. Exclude transport IDs, filenames and receipt timestamps from the facts digest. Compare versions within the same source slot. A delivery version never supersedes a payout version. Resolve a conflict only with a strictly newer trusted record that references the affected slot and an explicit recorded resolution by the lead.

### Deterministic rules, evaluated in order

```text
if conflict or ambiguous allocation or unsupported kind -> BLOCKED
if order or verified delivery is absent -> WAITING
if approval denied or collection violates amount rules -> BLOCKED
if partial and approval is pending -> WAITING
select agreement where start <= delivered_at < end
if agreement count != 1 or invalid deduction -> BLOCKED
deduction = fee_minor if mode == NET else 0 for INVOICED
expected = collected_minor - deduction
if payout absent or provisional -> WAITING with expected only
delta = expected - paid_minor
if delta == 0 -> MATCHED
otherwise -> REVIEW with SHORT if delta > 0 else OVER
```

Treat missing partial approval separately from inconsistent amounts. An explicit refusal of partial approval blocks the case. A missing amount is unknown. A finalized zero payout is valid. Reject unknown modes and net deductions above collection. Seed a NET fee of 7,000 minor units in scenario A and an INVOICED fee of 7,000 in isolated scenario B. Never activate both at the same instant for one account. Use the verified delivery instant for policy selection. Policy changes affecting past deliveries require a versioned, audited recomputation using the same invalidation path.

### State changes

A material change first sets `UPDATING` and increments the revision. A calculation publishes exactly one of `WAITING`, `BLOCKED`, `MATCHED` or `REVIEW`. A worker failure leaves the pending indicator with a linked operational error. Display action state separately. A sent inquiry cannot turn a monetary mismatch into a match.

For the reference parcel, net expected is 83,000. The difference is +10,000 at payout 73,000, zero at 83,000 and −2,000 at 85,000. Under separate invoicing the first difference is +17,000. All values are minor units.

## 5. Application API and review protocol

All paths below are relative to `/v1`. Authenticate browser users by session and services by separately scoped credentials. Require `Idempotency-Key` on mutating business commands. An event ID also survives transport retries. Never trust a merchant ID from a client body.

| Method and path | Contract and result |
|---|---|
| `POST /imports` · `GET /imports/{id}` | Multipart file plus order or payout kind. Return 202 after durable staging, then status, counts, line outcomes and resume cursor. |
| `POST /deliveries` · `POST /messages` | Accept a delivery or an inbound message. Return event ID and processing state. Duplicate facts return the existing reference. |
| `GET /cases` · `GET /cases/{id}` | Cursor list filtered by owner, state, age, reason or parcel. Detail includes revision, current calculation, citations, active draft and action state. |
| `POST /cases/{id}/assign` · `POST /messages/{id}/review` | Validate membership. Save owner or corrected label, selected verified order association and reason. |
| `POST /cases/{id}/drafts` | Submit final edited text plus expected revision and cited source IDs. Freeze payload. Return 201, draft ID and expiry. |
| `POST /drafts/{id}/decision` | Reviewer supplies expected revision, approve or reject and reason. Return 200 for commitment. An approval schedules the action. |
| `POST /conflicts/{id}/resolve` · `POST /jobs/{id}/replay` | Require lead for conflict resolution and lead or maintainer for replay. Reference a corrected record or the quarantined job and supply a reason. |
| `GET /cases/{id}/history` · `GET /health/summary` | Authorized timeline, redacted JSON export or counts. Include cutoff time and next cursor. |

### Draft and review

Render a template from verified references only. For the net example, suggest “Please check P-1042. We expected BDT 830 after the BDT 70 deduction. L-57 v2 shows BDT 730. Can you explain the BDT 100 difference?” Revalidate citations before freezing. A review request looks like this.

```json
{"expected_revision": 7, "decision": "approve", "reason": "Verified L-57 v2"}
```

Reject unauthenticated requests with 401, prohibited actions with 403 and out-of-scope objects with 404. Use 409 for a stale draft, command-key mismatch or evidence conflict, 410 for expiry, 413 for file size and 422 for semantic validation. Return a stable code, safe explanation and trace ID. Include current revision only if authorized. A GET never accepts a decision.

## 6. n8n workflow specifications

The six workflows are an operational unit. The application commits input and a job before notifying WF01. Call FastAPI through HTTP Request nodes with credentials stored in n8n. Every successful claim carries a job ID, lease token, case revision when relevant, trace ID and allowed next step. Pass sanitized references between nodes.

| Export | Trigger and node sequence | Completion and failure path |
|---|---|---|
| WF01 · Intake | Private Header Auth Webhook → validate job ID → claim through API → Switch on kind → Execute Sub-workflow. | Respond to the wake-up promptly. No claim means safe no-op. The committed job survives a lost notification. |
| WF02 · Import and reconcile | Sub-workflow trigger → Switch on import or case → Loop Over Items for chunks or fetch evidence → validate references → call rules → Switch on result → publish. | Chunk commits advance the import cursor. Case jobs store the result only for a current revision. |
| WF03 · Message triage | Sub-workflow trigger → resolve verified association → run local prediction → IF confidence and schema pass → save suggestion or route to manual queue. | A model error produces a visible manual task. No branch may assert collection or approve an action. |
| WF04 · Simulated inquiry | Sub-workflow trigger → look up receipt → check current action → request mock delivery → verify receipt → acknowledge. | An existing receipt ends the job. On uncertainty request lookup before any retry. A stale revision cancels the action. |
| WF05 · Recovery | Schedule every 15 seconds → sweep expired leases and drafts → list due IDs → Loop Over Items → wake WF01. | Process at most 50 IDs per sweep. Record oldest waiting time. A separate daily branch requests the sandbox retention task. |
| WF06 · Failure reporting | Error Trigger → select workflow ID, execution ID and safe category → notify internal incident endpoint. | No raw error payload leaves the node. Lease recovery remains independent if this workflow also fails. |

### Activation checklist

Import WF06 and child workflows first. Bind internal credentials and child IDs, set the error workflow on WF01–WF05 and verify the webhook route. Set Asia/Dhaka and publish the webhook and scheduled flows. Use the production webhook of the **local sandbox** for acceptance. Check a real triggered failure, including an unavailable error endpoint.

See [webhook behavior](https://docs.n8n.io/integrations/builtin/core-nodes/n8n-nodes-base.webhook/), [scheduling](https://docs.n8n.io/integrations/builtin/core-nodes/n8n-nodes-base.scheduletrigger/), [sub-workflows](https://docs.n8n.io/flow-logic/subworkflows/) and [error workflows](https://docs.n8n.io/flow-logic/error-handling/).

## 7. Concurrency and retries

### Atomic writes

Use short transactions. Create the unique parcel row if needed, then lock it with `SELECT FOR UPDATE`. Acquire child locks in the same order everywhere, from case to draft, decision, job and receipt. For multi-parcel operations lock parcels in sorted order or use one transaction per row. Never hold a lock during an external HTTP call.

| Command | Transaction behavior |
|---|---|
| Accept material evidence | Record evidence and replace the head, increment revision, invalidate drafts and unsent actions, write audit and enqueue `calc/{case}/{revision}`. Preserve historic approvals and receipts. |
| Submit draft | Require current REVIEW and valid evidence. Allow one pending draft and one successful inquiry per revision. Save immutable text, editor, references, deadline and a unique draft ID. |
| Decide | Verify reviewer, distinct author, pending state, same revision and server time strictly before expiry. Commit decision plus audit. Approval creates `inquiry/{draft_id}`. Rejection allows a new draft. |
| Commit mock receipt | Return a prior receipt first. Otherwise lock and verify approval, current revision, valid deadline and no prior receipt for this case revision. Insert receipt and finish job together. |
| Reject stale action | Record denial in an audit transaction that survives rejection. Return the reason and current authorized version. A rejected command creates no follow-up job. |

Drafts expire 24 hours after submission, including approved but undispatched actions. On expiry mark the action cancelled and permit resubmission after rechecking evidence. To replace pending text, submit a new draft with the prior draft ID. The server invalidates the old one atomically. The old ID remains invalid. Scope idempotent result lookup to the authorized caller and request digest. Repeated commands report historical outcome and current status separately.

### Claim and recovery semantics

Claim pending jobs using a short [PostgreSQL locking query](https://www.postgresql.org/docs/current/sql-select.html) with `SKIP LOCKED`. End the claim transaction before locking business records. Issue a new lease token each time. Require token and unexpired lease on every completion. Default lease is 60 seconds. Renew at 20 seconds for long imports. A worker that loses its lease stops publishing. Each valid intake row commits its outcome and event atomically. A resumed chunk skips completed rows. A staged file can contain a correction. Pause decisions and receipt creation for its listed parcels until their rows reach a terminal outcome.

Retry transient transport errors, 429 and 5xx at 15, 60 and 300 seconds after the initial attempt. Honor longer Retry-After values. Quarantine after four attempts including expired leases. Permanent errors go directly to review. Disable overlapping automatic node retries. See [n8n rate limits](https://docs.n8n.io/integrations/builtin/rate-limits/) and [PostgreSQL locking](https://www.postgresql.org/docs/current/explicit-locking.html).

## 8. Language processing and evaluation

**Question.** Does a small classifier identify the cases that deserve attention more reliably than keywords across Bangla, Banglish, English and mixed writing? A model result never establishes identity, fee, payout or authorization.

### Input and outputs

```json
{
  "event_id": "m1", "buyer_ref": "B-40",
  "text": "O-1042 duitar moddhe ekta rakhsi, 900 taka disi"
}
```

The trusted channel supplies the buyer reference separately from message text. Require the order’s buyer reference to match. If it does not, or several orders remain possible, leave the message unlinked for a verified association. Never merge using phone suffixes, fuzzy names or amount alone.

```json
{
  "intent": "partial_delivery", "score": 0.89,
  "claimed_minor": 90000, "order_hint": "O-1042",
  "needs_review": false, "model_id": "char-lr-demo-1"
}
```

The example score is illustrative. Normalize Unicode and map Bengali digits to ASCII in a derived copy. Preserve the original while retained. Extract an amount only from one unambiguous currency expression. Reject ranges or multiple candidates. Route low confidence, negation ambiguity, missing evidence and invalid output to a person.

### Experiment specification

1. Label one primary intent per message using precedence **payment discrepancy**, **partial delivery**, **return**, **delivery status**, **other**. A claim of keeping one item without a stated payout error is partial delivery. Record secondary issues as annotations.
2. Build separate training and validation material. Compare keyword rules and character 3–5 gram TF-IDF with logistic regression. Compare a locally available multilingual encoder if resources allow. Decide thresholds on validation data only. Start at 0.80 for suggestions and calibrate before freezing.
3. Reserve 120 independently written examples, 30 per writing style and six per primary class per style. Keep the same author template, parcel, paraphrases and transliterations in one partition. Have a second reader check ambiguous labels when available. Record disagreement.
4. Report macro-F1, payment-dispute recall, per-style confusion matrices, exact amount and ID extraction, abstention rate, latency and sample size. Count abstentions as misses for recall. Use [BanglaEComIntent](https://huggingface.co/datasets/Badhon/BanglaEComIntent) only as optional synthetic training material after reviewing terms and labels. Never mix it into the held-out benchmark.

## 9. Internal interfaces and privacy

### Service contract

The internal API is reachable only on the private network. Mutations use POST. Opaque job IDs alone cannot authorize work. Bind each service credential to allowed operations. Check kind, lease, merchant and revision on every job call.

| Internal route under `/internal` | Payload or result |
|---|---|
| `/jobs/claim` · `/jobs/renew` | Claim using job ID. Return 204 if already taken. Issue or extend a time-limited token bound to that job. |
| `/imports/chunk` | Accept expected cursor. Process up to 100 staged rows idempotently. Return counts, next cursor and completion status. |
| `/cases/evidence` · `/cases/evaluate` · `/cases/publish` | Return valid source references and reason flags, evaluate from the server snapshot and publish its result ID. Never accept a calculated amount from n8n. |
| `/messages/resolve` · `/messages/predict` · `/messages/route` | Check association, run inference and save a proposal or manual task. Workflow receives only status, routing flags and references. |
| `/actions/check` · `/actions/commit` · `/actions/lookup` | Evaluate eligibility, create the sandbox receipt and query it by stable action ID. The destination is fixed in application code. |
| `/jobs/fail` · `/jobs/sweep` · `/incidents` · `/retention` | Set next due time, return work references, log sanitized incidents or run the scheduled purge. Separate maintenance scope. |

### Operator and execution security

Use framework-managed password verification with seeded demo users provisioned locally. Issue opaque server sessions with Secure, HttpOnly and SameSite cookies. Rotate the session at login. Enforce a 30-minute idle expiry and eight-hour absolute expiry. Validate origin and an anti-CSRF token on browser mutations. Throttle login attempts. Logout revokes the session.

Apply the [OWASP CSRF guidance](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html). In n8n set `EXECUTIONS_DATA_SAVE_ON_SUCCESS` and `EXECUTIONS_DATA_SAVE_ON_ERROR` to `none`. Disable progress and manual execution saving. Enable pruning. Verify against the selected [execution settings](https://docs.n8n.io/hosting/configuration/environment-variables/executions/).

Redact bodies, cookies, tokens, names and addresses. Use allowlisted JSON fields for exports. Scan [exported workflow files](https://docs.n8n.io/workflows/export-import/) for pinned data, credential bindings, URLs and imported authentication headers before sharing.

## 10. Verification environment and telemetry

Run release tests on a recorded reference host. The suggested budget is four logical CPUs and 8 GiB available memory with the metrics profile off. If the actual environment differs, publish the hardware, limits and versions with the results.

### Workloads and targets

| Check | Repeatable procedure | Decision |
|---|---|---|
| Read latency | Seed 1,000 parcels. Warm with 50 reads, then make 500 case-detail requests at concurrency five through the gateway. | Nearest-rank p95 below 500 ms. Report errors separately. |
| Correction latency | Run 100 distinct corrections at one per second with the notification path available. Measure committed input to current result using server times. | p95 at most 15 s. Every final revision must publish or produce an explained failure. |
| Bulk ingestion | Import 1,000 mixed payout rows including duplicates, bad values and a conflict. Kill a worker after a chunk and resume. | Terminal row counts sum to 1,000. Show elapsed time, peak memory and distinct accepted IDs. |
| Reordering | Shuffle equivalent inputs 100 times with recorded seeds. Race two decisions and two workers against a correction in 50 trials per forced ordering. | Identical final facts, no duplicate effects and zero obsolete receipts. |
| Recovery | Stop n8n after an accepted event. Restart with one webhook lost, then restore an isolated backup. | Sweep recovers accepted work. Record recovery time and compare snapshots against the SAD targets. |

### Observability

Count exposure once per current REVIEW case. Sum positive differences separately from absolute negative differences. Age starts at the first unresolved divergence and resets after a match. Track accepted events by outcome, duration by job kind, oldest due job age, failed attempts, dead letters, blocked cases, stale approvals, duplicate actions prevented and inference fallback rate. Use bounded labels only. Trace IDs belong in structured logs. Never use order IDs, parcel IDs or customer text as metric labels.

Alert the local operator when due work is older than two minutes, a lease repeatedly expires, any new job enters quarantine, or there is no successful sweep for two minutes. A heartbeat monitor outside n8n detects scheduler loss. Disable dispatch immediately on an access violation, unexplained duplicate receipt or stale approval success. Preserve evidence and require a passing regression before reopening.

### Release evidence

Store the build revision, workflow and model versions, fixture manifest, test command, environment, counts, raw timings and redacted failure traces. Keep a failed result in the history after repair. Thresholds are design goals until measured.

## 11. Requirements and acceptance tests

The IDs below connect product behavior to implementation and the SOW work sequence. Each row describes an executable test to write and the evidence it must produce. No result is claimed in this design.

| Test | PRD | Work | Required proof |
|---|---|---|---|
| T01 | R01 | W02 | Reimport the same file, reject malformed headers and non-BDT rows, then reconcile per-line counts after a crash. |
| T02 | R02 | W02 | Reuse an event ID identically and then with changed content. Show the duplicate and conflict paths. |
| T03 | R03 | W02 | Exercise a missing order, ambiguous references and a valid association. No guessed link. |
| T04 | R04 | W03 | Assert exact minor units for both agreements, overpayment, zero, missing terms, partial approval and provisional settlement. |
| T05 | R05 | W03 | Correct a submitted dispute. Reject a stale API action, preserve both calculations and produce no receipt. |
| T06 | R06 | W04 | Run the four-style benchmark, ambiguous extraction and model-offline path. Save a reviewer correction. |
| T07 | R07 | W05 | Verify queue filters, ageing, keyboard navigation, narrow screen and stale refresh warning. |
| T08 | R08 | W05 | Cite verified facts, freeze edited text and prove replacement invalidates the previous submission. |
| T09 | R09 | W05 | Reject self-review, duplicate decisions, expired approvals and a stale browser tab. Verify rejection reason. |
| T10 | R10 | W06 | Lose the success response, recover the receipt, race dispatch against correction and prove both orderings. |
| T11 | R11 | W06 | Simulate 429, 5xx, abandoned lease and exhausted attempts. Replay once with a reason and trace. |
| T12 | R12 | W06 | Compare summary counts and exported history to known cases. Confirm separate short and over totals. |
| T13 | N01 | W07 | Run monetary fixtures and the full concurrency suite. Inspect unauthorized and duplicate counts. |
| T14 | N02 | W07 | Disable the webhook and error endpoint. Restart and account for every committed event. |
| T15 | N03 | W07 | Collect the defined latency and bulk run reports. Preserve any miss. |
| T16 | N04 | W07 | Record test counts and scores. Verify fallback is the default when either threshold fails. |
| T17 | N05 | W07 | Test cross-merchant IDs, roles, forged requests, external egress and sensitive-marker scans. |
| T18 | N06 | W08 | Rebuild, rebind workflows, restore off-volume backup and run both reference paths in isolation. |

**Failure handling.** A failing safety test blocks release. A skipped test is unverified. Record non-safety exceptions using the SOW review process. Run the same suite again after any workflow, policy, model or schema change.

## 12. Workflow regression and release comparison

**Purpose.** W07 must detect a workflow that returns a plausible answer but takes an unsafe action. Run the comparison alongside T13–T17 for every proposed release. Block approval of the build if a required check cannot be reproduced.

### Paired replay

1. Freeze the fixture manifest, starting database snapshot, random seeds, clock schedule and expected outcomes. Identify the last accepted bundle and the candidate by commit, n8n exports, schema, rules and model versions. On the first run use independently specified expected outcomes as the baseline and mark the previous bundle unavailable.
2. Start a fresh, isolated Compose project for each run. Bind each copy to its own databases and local mock endpoints. Apply the bundle’s migrations and import its workflows. Deny external connections. Fail setup if a live credential or destination is present.
3. Feed the same events through the entry points in the same order. Control correction and receipt order with test barriers. Capture redacted service calls, case revisions, state transitions, decisions, receipts, pending work and outbound attempts. Wait for a declared terminal condition or fail the run on timeout.
4. Map generated IDs to fixture references. Compare amounts, ordered dependencies, evidence, counts and final outcomes to the expected results and then between versions. Do not compare arbitrary UUIDs or exact wall-clock timings. Check latency separately under T15.

### Prove that the tests detect faults

| Deliberate change in an isolated test copy | Expected signal |
|---|---|
| Ignore a correction immediately before delivery | T13 detects a prohibited receipt even if the final case reads Matched. |
| Drop a pending job after a missed webhook | T14 finds an accepted event with no terminal outcome or scheduled work. |
| Route an uncertain prediction as a confirmed claim | T16 detects a missing manual review. T13 rejects any resulting change to money. |
| Attempt a call outside the sandbox | T17 records the denied attempt and fails the candidate. No external request should succeed. |

### Review report

Record the smallest failing input sequence, expected and observed effects, workflow step, known-good version and rollback instructions. Report planted faults detected out of four, false alarms on an unchanged run, wall time and metered cost per run. Label unmeasured costs as unknown.

Require detection of all four faults and no false alarms on the unchanged control. Any unexplained change in financial results, access, external effects or receipt count blocks release. Keep the previous compatible bundle until the candidate passes. Follow SAD section 6 for rollback.
