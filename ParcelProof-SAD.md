# Courier Dispute Desk — Software Architecture Document

**SAD · Version 1.0 · 23 December 2026 · Proposed baseline**

## 1. System context and responsibilities

**Architectural decision.** Run a single-merchant system on one host. Let n8n coordinate the investigation and recovery process. A FastAPI application owns the authorized case record and monetary rules. PostgreSQL holds durable state. A local model provides suggestions. The only delivery destination is a simulator.

```mermaid
flowchart TD
  A["Merchant team"] --> B["React desk"]
  B --> D["FastAPI case service"]
  C["Fixture import and events"] --> D
  D --> E["PostgreSQL"]
  D --> F["n8n workflows"]
  F --> D
  D --> G["Local NLP model"]
  E --> H["Sandbox receipt ledger"]
```

### Who trusts whom

- Operators authenticate through the desk. Their role and merchant membership are loaded on the server. A URL, message or file cannot confer new permissions.
- The fixture producer can submit verified records for one configured courier. Analysts can upload order and payout exports and flag errors. The collection confirmation uses a separate delivery-source identity.
- n8n receives work references and bounded access to job operations. Its editor belongs to the maintainer. Users do their work through React.
- The model reads prepared text inside the application boundary. It has no database credentials, network access, approval functions or payment tools.
- The receipt ledger is a restricted set of tables in the same application database. A receipt denotes a successful simulation only.

**Boundary of assurance.** The sandbox can serialize a correction and receipt under one database lock. A remote courier cannot be assumed to share that transaction. A live adapter needs separate design and proof of its delivery semantics.

## 2. Containers and deployment

| Component | Owns | Interface and failure behavior |
|---|---|---|
| Web gateway and React | Browser routes, upload preview, role-specific screens and accessible updates. Node.js builds the TypeScript client. | One origin over local TLS. Proxy only public application paths. Poll active cases every five seconds. Preserve the last result with a stale indicator. |
| FastAPI application | Authentication, validation, current evidence, policies, reconciliation, review commands, audit and mock receipts. | JSON and CSV over HTTP. A write succeeds only after commit. Readiness fails if the database or schema is unavailable. |
| n8n Community Edition | Job selection, independent workflow branches, scheduling, investigation steps and recovery orchestration. | Internal authenticated webhooks and scoped API calls. Scheduled polling picks up missed notifications. |
| PostgreSQL | One application database and a separate n8n database with distinct owners. | Private network. Application migrations use a dedicated identity. Runtime roles do not own tables. |
| Local inference module | Frozen text pipeline, class scores, extraction and model metadata. | Called via an application job operation. Timeout or missing model leads to manual triage. |
| Metrics profile | Prometheus collects counters. Grafana shows queue age, latency and failure counts. | Optional local containers. The core desk exposes a health view even if the metrics profile is disabled. |

### Runtime layout

Use Docker Compose with persistent database and n8n volumes. Expose the desk on loopback port 8443. Bind the maintainer editor only to loopback port 5678. Keep database access and internal endpoints off public interfaces. Use a dedicated private network, a trusted local certificate and an explicit outbound deny policy for test execution. Verify the policy with an egress probe before replay.

Pin images by digest and lock application dependencies during setup. Record architecture, versions and the imported workflow IDs in the release manifest. Store local secrets outside the repository. Preserve the n8n encryption key separately for recovery. A fresh install must work from example configuration without production credentials.

### Reference constraints

Use the [self-hosting documentation](https://docs.n8n.io/hosting/installation/docker/) and [edition comparison](https://docs.n8n.io/hosting/community-edition-features/). The design carries roles, approvals and audit in the application. It requires no paid n8n project sharing, external secrets feature or built-in Git environments.

## 3. Ingestion and recovery

A caller receives an acknowledgement only after the application records a durable outcome. Asynchronous processing begins from a committed job. The fast notification can disappear without losing the record.

```mermaid
flowchart TD
  A["Authenticated input"] --> B{"Valid identity and schema?"}
  B -->|No| C["Record rejection"]
  B -->|Yes| D["Lock parcel and compare revision"]
  D --> E{"Effective change?"}
  E -->|No| F["Record duplicate or history"]
  E -->|Yes| G["Invalidate prior work and queue job"]
  G --> H["n8n claims committed work"]
  H --> I["Publish result if revision is current"]
```

### Transaction boundaries

1. **Accept.** Lock the parcel before updating its effective evidence. Compare source version and identity. For a material change, advance the revision, invalidate earlier decisions and enqueue work in the same commit. A conflict also blocks the case.
2. **Notify.** Send the opaque job ID to a private n8n webhook after commit. If that fails, leave it pending. A published schedule discovers pending or expired work.
3. **Investigate.** n8n claims a lease, obtains the required source references, calls the rules service and branches on its result. Each operation checks the lease and expected revision.
4. **Publish.** Update the derived case and mark the job complete atomically. A late result becomes superseded. The new revision already has its own job.

**Safety window.** From ingestion commit until recalculation ends, the UI shows “Updating evidence”. Both approval and delivery fail closed even if the browser still displays the previous result.

## 4. Approval, correction and dispatch

The same version check applies at submission, review and final receipt. A reviewer may spend hours considering a case. No database transaction remains open during that time.

```mermaid
flowchart TD
  A["Analyst submits revision 7"] --> B["Reviewer opens frozen text"]
  B --> C{"Which change commits first?"}
  C -->|Correction| D["Revision 8 invalidates draft"]
  D --> E["Old approval rejected"]
  C -->|Approval| F["One action queued"]
  F --> G{"Still current at receipt?"}
  G -->|No| H["Cancel unsent action"]
  G -->|Yes| I["Commit one simulated receipt"]
```

### What the guarantees cover

- Approval writes the decision, audit entry and a durable work item in one database transaction. The review role is checked on the server. The submitted content is immutable.
- Dispatch locks the same parcel, reads its current revision, checks expiry and validates the approved draft. It creates the receipt in the same transaction as the action status. Repeated requests return the original receipt.
- If a correction commits first, dispatch cannot produce the outdated receipt. If the receipt commits first, the correction leaves the historical receipt intact. Logs distinguish those two orderings.
- A lost success response is ambiguous to the caller. Read the ledger before retrying. Do not infer failure merely from a network timeout.

### Before any external delivery

Obtain a documented destination key, receipt lookup, retry semantics and a method for managing corrections after send. Without reliable confirmation, move the action to human investigation. The local guarantee is intentionally limited to the simulator.

## 5. Security, privacy and failure isolation

Treat imported rows and buyer messages as untrusted input. Keep reference IDs and structured reasons in n8n. Fetch original evidence through the authorized case service only. The security baseline follows [OWASP authorization](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html), [session management](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html) and [logging](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html) guidance.

| Failure or misuse | Control | Evidence required |
|---|---|---|
| User changes a resource ID or merchant parameter | Derive scope from identity on every request and use compound keys. Reject access before returning metadata. | A second fixture merchant cannot read, mutate or export the first merchant’s record. |
| A message requests an action or includes markup | Render escaped text. The model proposes a category and fields only. Money comes from verified records. | Hostile text remains visible as text and creates no command. |
| Someone resubmits an old approval | Distinct reviewer, immutable content, revision and expiry checks under a parcel lock. | Browser and direct API tests return a stale decision with no receipt. |
| Credential appears in an export | Replace bindings, clear pinned data, scan headers and inspect logs before distribution. | Clean workflow export imports into a fresh instance with new bindings. |
| Job fails after partial work | Commit stage results once, lease jobs, check prior results and quarantine after bounded attempts. | Repeated execution yields the same case and one receipt at most. |
| Database or workflow editor is unavailable | Stop writes on database loss. During n8n downtime, accept valid events into durable pending work. | Restart exercise reconciles every accepted ID. |

### Data lifecycle for the sandbox

Use fictional files. Keep uploaded bytes only during validation. Persist permitted fields, source file fingerprint and line numbers. Delete original and normalized message text after seven days. Retain structured facts, redacted audit and receipts for 30 days, then purge expired fixture sets in dependency order. Prevent purge of active cases and surface overdue retention to the lead. Do not store buyer text in audit records.

Maintain immutable history for the runtime role. A separate maintenance identity executes and logs expiry. A pilot needs its own retention review, deletion process, backup policy and explicit data permission before loading merchant records.

## 6. Operations and architectural decisions

### Release and recovery

Run the reference system on one host. A host failure interrupts all components. Target a recovery time of 60 minutes and at most 24 hours of lost demo records after host loss, assuming a successful daily backup. A process restart should lose no committed data.

1. Create consistent backups of both databases during a quiet window and record the workflow release, model ID and configuration manifest. Keep seven daily snapshots off the application volume. Protect the backup and keep key material separately.
2. Restore into an isolated copy with dispatch disabled. Check the schema revision, n8n credentials, record counts, open jobs and receipt uniqueness. Apply the purge policy to restored data before enabling access.
3. Run the reference dispute and reconcile pending actions against receipts. Enable scheduled work only after counts agree. Record elapsed time and backup age. A failed restore blocks acceptance.
4. For rollback, disable dispatch, preserve the event log, restore the previous compatible app, model and workflow set, then re-evaluate queued work. Prefer a forward migration if a rollback would discard accepted events.

### Decisions and revisit conditions

| Decision | Benefit and cost | Revisit when |
|---|---|---|
| Modular FastAPI service | One transactional boundary keeps corrections and receipts consistent. The application shares a failure domain. | Inference needs separate compute or sustained load affects case reads. |
| Database jobs with n8n scheduling | Easy inspection and replay. Polling adds delay. | Measured backlog exceeds the target after batching and query tuning. |
| Local classifier with templates | Reproducible runs and no mandatory inference bill. Limited coverage of unfamiliar expressions. | Reviewed examples justify a stronger model that passes the same evaluation. |
| One adapter and one merchant | Manageable validation and deployment. No evidence of shared-host tenant isolation at scale. | A second approved merchant or courier supplies a verified contract. |
| Sandbox receipt in PostgreSQL | Enables deterministic fault testing. Real network delivery remains unproven. | A pilot explicitly requires contacting an outside party. |

### Operational ownership

The lead reviews blocked work and age. The maintainer owns failed executions, backups and release rollback. The reviewer owns each inquiry. Check [n8n’s current license](https://github.com/n8n-io/n8n/blob/master/LICENSE.md) and applicable commercial arrangements before offering a hosted service or redistributing software. The proposed release is for a personal portfolio demonstration.
