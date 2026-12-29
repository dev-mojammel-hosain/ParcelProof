<!-- Before publishing: place the project cover at docs/assets/cover.png. Interface diagrams are conceptual until real application screenshots are available. -->

<div align="center">

# ParcelProof

**Every parcel reconciled. Every discrepancy explained. Every decision traceable.**

A cash-on-delivery reconciliation and dispute-management platform for e-commerce merchants, combining evidence-based calculations, human review and workflow automation.

![ParcelProof project cover](docs/assets/cover.gif)

<p align="center">
  <img src="https://skillicons.dev/icons?i=python,fastapi,postgres,docker,nodejs,react,ts,git" alt="Python, FastAPI, PostgreSQL, Docker, Node.js, React, TypeScript and Git">
</p>

<p align="center">
  <img src="https://img.shields.io/badge/SQLAlchemy-a82b38?style=flat-square&logo=sqlalchemy&logoColor=white" alt="SQLAlchemy">
  <img src="https://img.shields.io/badge/Alembic-Migrations-334155?style=flat-square" alt="Alembic">
  <img src="https://img.shields.io/badge/n8n-planned-ea4b71?style=flat-square&logo=n8n&logoColor=white" alt="n8n planned">
  <img src="https://img.shields.io/badge/pytest-0a7ea4?style=flat-square&logo=pytest&logoColor=white" alt="pytest">
</p>

![Development](https://img.shields.io/badge/Status-Active%20development-2563eb?style=flat-square)
![Domain](https://img.shields.io/badge/Domain-E--commerce%20%26%20Logistics-0f172a?style=flat-square)
![Currency](https://img.shields.io/badge/Currency-BDT-0f766e?style=flat-square)
![Automation](https://img.shields.io/badge/n8n-Integration%20planned-ea4b71?style=flat-square&logo=n8n&logoColor=white)

[The problem](#the-problem) · [How it works](#how-it-works) · [Features](#product-functionality) · [Interfaces](#user-interfaces) · [Architecture](#system-architecture) · [Setup](#local-development) · [Progress](#development-progress)

</div>

## What is ParcelProof?

When an online store sells a product through cash on delivery (COD), the courier collects money from the customer and settles the money owed to the merchant according to an agreed fee structure. Orders, deliveries, fees, payouts and messages may arrive separately. A mismatch can be difficult to explain, especially when payout statements are provisional, records are duplicated or later corrected, or the courier's message conflicts with trusted data.

ParcelProof is designed to reconcile these records, calculate what the merchant should receive, identify discrepancies, and organize evidence-backed disputes for a human reviewer. The intended product uses n8n for orchestration and local language classification to assist with message triage, while keeping the system of record, monetary calculations and approval rules in a typed backend.

> **Project status:** Product scope, architecture and engineering requirements are specified. B00–B05 passed as of 24 December 2026, covering the local infrastructure, data model, API and authentication foundations. The reconciliation engine, n8n workflows, NLP and operator interface remain upcoming. The scenarios and UI diagrams below describe the intended complete product, not completed production features.

## The problem

| Existing merchant workflow | Intended ParcelProof solution |
| --- | --- |
| Reconcile orders and courier payouts manually across files. | Import and connect independent order, delivery, fee and payout evidence. |
| Treat an incomplete or provisional statement as final. | Wait for finalized payout evidence before opening a financial discrepancy. |
| Calculate partial COD collections or fee deductions by hand. | Apply explicit fee agreements and deterministic BDT calculation rules. |
| Chase courier messages without consolidated context. | Organize related communications, evidence references and case history. |
| Corrected statements create confusion or duplicate disputes. | Track revisions, invalidate stale decisions and recover safely from retries. |
| Unreviewed disputes can lead to incorrect financial communication. | Require authorized review of an evidence-backed draft before simulated dispatch. |

## How it works

```mermaid
flowchart LR
    A["Merchant orders"] --> E["Validate and reconcile"]
    B["Verified deliveries"] --> E
    C["Fee agreement"] --> E
    D["Courier payout statement"] --> E
    E --> F{"Final evidence complete?"}
    F -->|No| G["Wait or investigate"]
    F -->|Yes| H["Calculate expected payout"]
    H --> I{"Matches actual payout?"}
    I -->|Yes| J["Mark matched"]
    I -->|No| K["Open discrepancy case"]
    K --> L["Review evidence and draft inquiry"]
    L --> M["Independent approval"]
    M --> N["Simulated dispatch and receipt"]
```

The key distinction is that **the courier's message is not proof of a financial settlement**. A message may suggest an issue, but the reconciliation decision requires trusted order, delivery, fee agreement and finalized payout evidence.

| Step | System behavior |
| --- | --- |
| 1. Import | Receive order, delivery, payout and communication records from the supported sources. |
| 2. Validate | Check source identity, row format, revisions, duplicates, conflicts and completeness. |
| 3. Reconcile | Compute expected settlement using the verified collected amount and effective agreement. |
| 4. Detect | Compare expected settlement with the finalized amount and open relevant cases. |
| 5. Investigate | Assemble calculation details, source versions, related messages and proposed actions. |
| 6. Review | Require an authorized, independent reviewer to assess the draft and current evidence. |
| 7. Record | Simulate approved dispatch, save the receipt and retain a traceable decision history. |

## Example: a COD payout discrepancy

A customer places an order valued at ৳1,500. The courier's verified delivery record shows a partial COD collection of ৳900. Under the applicable agreement, the merchant expects a fee of ৳70 to be deducted from the payout.

| Evidence | Amount |
| --- | ---: |
| Original order value | ৳1,500 |
| Verified COD collected | ৳900 |
| Net-deducted courier fee | ৳70 |
| **Expected merchant payout** | **৳830** |
| Final reported settlement | ৳730 |
| **Shortfall to investigate** | **৳100** |

```mermaid
flowchart LR
    A["Verified COD: 900 BDT"] --> C["Expected: 830 BDT"]
    B["Agreed fee: 70 BDT"] --> C
    C --> E["Compare"]
    D["Final payout: 730 BDT"] --> E
    E --> F["Shortfall: 100 BDT"]
    F --> G["Draft discrepancy inquiry"]
```

A separate invoice for the fee would change the calculation: the expected payout would instead be ৳900, creating a ৳170 shortfall on the same final settlement. The fee treatment must come from the effective agreement, not an AI guess.

### What happens if the courier changes its payout statement?

```mermaid
flowchart TD
    A["Provisional payout: 730 BDT"] --> B["Wait for final evidence"]
    B --> C["Final payout: 730 BDT"]
    C --> D["Open 100 BDT discrepancy"]
    D --> E["Prepare reviewable draft"]
    E --> F["Corrected final payout: 830 BDT"]
    F --> G["Recalculate and invalidate stale draft"]
    G --> H["Matched; retain history"]
```

Duplicate imports should not create duplicate cases. A corrected statement must supersede old evidence, make a stale draft ineligible for approval and preserve the audit trail. This is an illustrative product scenario, not a live courier integration or benchmark.

## Who uses ParcelProof?

| Role | Responsibilities |
| --- | --- |
| Merchant operations analyst | Import records, review the reconciliation queue, investigate discrepancies and prepare drafts. |
| Independent reviewer | Confirm evidence, approve or reject a proposed action, and prevent self-approval. |
| Operations lead | Monitor outstanding cases, queues, failures and team activity. |
| Maintainer | Manage the local services, job recovery, configuration and technical diagnostics. |

## Product functionality

**Implemented** indicates a verified foundation in the repository. **Planned** describes the specified upcoming product behavior.

| Module | Capabilities | Status |
| --- | --- | --- |
| Authentication and authorization | Seeded identities, password hashing, authenticated sessions, CSRF and permission checks | Implemented foundation |
| Data model | Merchant, users, sources, agreements, parcels, evidence, cases, jobs, receipts and audit records | Implemented foundation |
| API foundation | Typed FastAPI service, migrations and domain persistence | Implemented foundation |
| Source intake | Structured file ingestion, validation, import results and controlled source handling | Planned |
| Evidence integrity | Revision tracking, duplicates, source conflicts, effective agreements and finality checks | Planned domain behavior |
| Reconciliation | Expected payout, actual payout, partial collection, fee handling and discrepancy classification | Planned |
| Case management | Work queue, case records, evidence timeline, calculation history and stale-state handling | Planned |
| NLP-assisted triage | Classify English, Bangla, Banglish and mixed-language courier messages, with human review | Planned |
| Draft preparation | Evidence-linked inquiry drafts with controlled templates | Planned |
| Approval | Role-separated review, reject/approve, immutable draft snapshots and version checks | Planned |
| n8n orchestration | Intake, reconciliation, language triage, simulated dispatch and recovery workflows | Planned |
| Receipts and audit | Store outcomes, decisions, receipt references and traceable event history | Planned domain behavior |
| Recovery | Retry failed jobs, deduplicate effects and report operational incidents | Planned |
| Operator interface | Import screens, queue, case detail, message review, approvals and health | Planned |

## User interfaces

The following screen flow shows the intended operator experience. It is a conceptual navigation diagram, not a screenshot of shipped software.

```mermaid
flowchart LR
    A["Sign in"] --> B["Operations dashboard"]
    B --> C["Source imports"]
    B --> D["Reconciliation queue"]
    D --> E["Case detail"]
    E --> F["Messages and evidence"]
    E --> G["Prepare inquiry draft"]
    G --> H["Independent review inbox"]
    H --> I["Decision and receipt"]
    B --> J["Job health and audit"]
```

### Interface design inventory

| Screen | Main information and controls |
| --- | --- |
| Sign-in | Authenticated session and role-appropriate access. |
| Operations dashboard | Reconciliation queue summary, aging and outstanding case categories. |
| Import history | Source, file status, row validation, duplicates, conflicts and import errors. |
| Import preview | Parsed records, accepted/rejected rows and validation feedback. |
| Work queue | Filters by source, parcel, age, case status and discrepancy category. |
| Case detail | Expected and actual payout, difference, agreement, source revisions and calculation breakdown. |
| Evidence timeline | Linked order, delivery, statement and message records, including corrected versions and stale warnings. |
| Message review | Original text, proposed language/intent classification, confidence and operator correction. |
| Draft editor | Proposed inquiry, evidence references and frozen revision context. |
| Reviewer inbox | Pending drafts, independent approval controls and current-evidence validation. |
| Receipt and case history | Decision, simulated dispatch result, receipt and previous revisions. |
| Operations and audit | Job health, retry/recovery controls, incidents and auditable history. |

### Conceptual case-detail layout

```mermaid
flowchart TB
    A["Case: parcel reference + discrepancy status"]
    A --> B["Expected / actual / difference"]
    A --> C["Evidence and source revisions"]
    B --> D["Calculation and effective fee agreement"]
    C --> E["Order · Delivery · Payout · Messages"]
    D --> F["Proposed action + review state"]
    E --> F
    F --> G["Independent reviewer decision"]
```

Real interface screenshots should replace or complement these conceptual diagrams after the relevant UI development batches pass.

## Automation design: n8n

n8n is intended to coordinate repeatable workflows, while the API remains responsible for financial calculations, validation, approval rules and persistent state. A workflow must not independently invent a payout amount or bypass the review process.

```mermaid
flowchart LR
    A["Source event"] --> B["n8n intake"]
    B --> C["API validation and persistence"]
    C --> D["Reconciliation job"]
    D --> E["Case or matched result"]
    E --> F["Language triage / draft assistance"]
    F --> G["Human approval gate"]
    G --> H["Simulated dispatch"]
    H --> I["API receipt and audit"]
    H -->|Failure| J["Recovery / incident workflow"]
    J --> I
```

| Workflow area | Intended responsibility |
| --- | --- |
| Intake and validation | Route incoming records to the approved API and handle rejected events. |
| Reconciliation | Schedule calculation against trusted, current evidence. |
| Language triage | Route message classification and uncertain results to human review. |
| Simulated dispatch | Process approved proposals without sending real courier communications. |
| Recovery | Resume or retry failed operations without duplicating completed effects. |
| Failure reporting | Preserve failures and surface incidents to operators. |

## System architecture

```mermaid
flowchart TB
    O["Merchant operators and reviewers"]
    O --> UI["React operator desk - planned"]
    UI --> GW["Private gateway - planned"]
    GW --> API["FastAPI domain API"]
    API --> DB[("PostgreSQL application database")]
    API --> AUTH["Session and role enforcement"]
    SOURCES["Order / delivery / fee / payout fixtures"] -.-> N8N["n8n - planned"]
    N8N -.-> API
    N8N -.-> NDB[("Separate n8n database")]
    API -.-> REC["Reconciliation and case services - planned"]
    REC -.-> DB
    API -.-> NLP["Local NLP classification - planned"]
    REC -.-> APP["Human approval and simulated dispatch"]
    APP -.-> DB
    API -.-> OBS["Health, audit and recovery"]
```

### Design principles

- **Single source of truth:** PostgreSQL stores application state; n8n coordinates rather than owns financial decisions.
- **Evidence before calculation:** Financial conclusions depend on trusted, current source revisions and effective fee agreements.
- **Deterministic money logic:** BDT settlement rules are implemented in the domain layer, not delegated to a language model.
- **Least privilege:** Separate roles and databases, authenticated sessions, independent review and scoped permissions.
- **Safe automation:** Retry and deduplicate jobs, retain receipts and block stale or unauthorized proposals.
- **Local-first scope:** One fictional merchant and controlled test fixtures; no actual bank, courier payment or external financial action.

## Technology stack

<p align="center">
  <img src="https://skillicons.dev/icons?i=python,fastapi,postgres,docker,nodejs,react,ts,git" alt="Python, FastAPI, PostgreSQL, Docker, Node.js, React, TypeScript and Git">
</p>

<p align="center">
  <img src="https://img.shields.io/badge/SQLAlchemy-a82b38?style=flat-square&logo=sqlalchemy&logoColor=white" alt="SQLAlchemy">
  <img src="https://img.shields.io/badge/Alembic-Migrations-334155?style=flat-square" alt="Alembic">
  <img src="https://img.shields.io/badge/n8n-planned-ea4b71?style=flat-square&logo=n8n&logoColor=white" alt="n8n planned">
  <img src="https://img.shields.io/badge/pytest-0a7ea4?style=flat-square&logo=pytest&logoColor=white" alt="pytest">
</p>

| Layer | Technology | Purpose / delivery |
| --- | --- | --- |
| API | Python, FastAPI, Pydantic | Typed API, request validation, domain services |
| ORM and persistence | SQLAlchemy, PostgreSQL, Alembic | Data model, migrations, constraints and transaction boundaries |
| Security | Argon2id, session cookies, CSRF checks | Authentication and role-aware requests |
| Infrastructure | Docker, Docker Compose | Reproducible local services and isolated databases |
| Tooling | Node.js 24+, npm | Project commands, setup and batch verification |
| Automation | n8n Community Edition | Planned orchestration and job handling |
| Frontend | React, TypeScript | Planned operations and reviewer interface |
| Language assistance | Local NLP classification | Planned multilingual message triage |
| Testing | pytest, Node test tools | API, authentication and infrastructure checks |
| Browser tests | Playwright | Planned end-to-end UI verification |
| Monitoring | Prometheus, Grafana | Optional planned operational observability |

## Requirements and safeguards

### Functional requirements

- Import structured source records, validate identity and retain revisions.
- Resolve duplicate or conflicting evidence without silently overwriting facts.
- Use verified collected COD, effective fee treatment and finalized payout statements to calculate discrepancies.
- Create auditable cases and update them when relevant source evidence changes.
- Provide human-reviewed message classification and evidence-linked draft generation.
- Reject stale approvals and prevent the draft author from independently approving their own action.
- Simulate dispatch only after approval, with receipts and recovery controls.

### Non-functional requirements

| Requirement | Design approach |
| --- | --- |
| Financial correctness | Deterministic BDT rules, explicit agreements and tests of partial payment and fee variants. |
| Integrity | Immutable history where required, source revisions, constraints and idempotency. |
| Security | Password hashing, session validation, CSRF protection and separated application/automation roles. |
| Reliability | Durable records, transactional decisions, recoverable jobs and duplicate protection. |
| Traceability | Every case and decision links to evidence, calculations and responsible identities. |
| Usability | Clear amount breakdowns, queue filters, exceptions, approval status and recovery controls. |
| Privacy | Local-only development fixtures; no production customer records in the demonstration. |

## Local development

**Prerequisites:** Node.js 24+, npm, Docker with Compose, Git, and the disk capacity required by the project's doctor check. Follow the repository setup guidance before starting services.

```bash
git clone https://github.com/dev-mojammel-hosain/ParcelProof.git
cd ParcelProof
npm run doctor
npm run init-env
npm run up
npm run migrate
npm run seed
npm run check
```

Stop local development services when finished:

```bash
npm run down
```

Use seeded development identities and fictional data only. The gateway/TLS batch is still pending at this snapshot, so the browser operator workflow is not yet available as a complete runnable product. Do not expose internal database/API ports or commit credentials.

## Testing and engineering evidence

| Verified area | Evidence as of B05 |
| --- | --- |
| Environment foundation | Doctor checks and local Docker service setup verified in closed batches |
| Database | 28 business tables in the application schema, two migration revisions |
| Authentication | Session handling, role isolation, Argon2id password hashing and CSRF foundation |
| API tests | 232 pytest tests recorded in the project state |
| Closed batches | B00–B05 passed |

See [development state](.parcelproof/PROJECT_STATE.md), [development ledger](.parcelproof/DEVELOPMENT_LEDGER.md) and [requirements traceability](docs/REQUIREMENTS_TRACEABILITY.md) for verification records.

Planned acceptance coverage includes duplicate imports, conflicting evidence, provisional versus final statements, partial COD collection, fee treatment, corrected statements, stale approvals, review separation, simulated dispatch and recovery. These complete product scenarios have not passed acceptance testing at this snapshot.

## Development progress

Snapshot: **24 December 2026**. Six of 31 development batches passed.

| Stage | Scope | Status |
| --- | --- | --- |
| B00–B05 | Environment, service foundation, data model, authentication | Passed |
| B06 | Gateway and TLS | Next |
| B07–B08 | n8n foundation and fixtures | Planned |
| B09–B14 | Intake, evidence and reconciliation domain workflows | Planned |
| B15–B17 | Language triage and draft assistance | Planned |
| B18–B21 | Operator desk and reviewer experience | Planned |
| B22–B24 | Receipts, recovery and operations | Planned |
| B25–B30 | Acceptance, verification and handover | Planned |

**Current limitations:** The domain reconciliation engine, n8n workflow integrations, NLP and operator desk are not yet delivered. The intended pilot is limited to one fictional merchant, BDT settlement and simulated dispatch. It is not a courier, payment or refund processing service. No live public deployment or real courier payout processing is claimed.

## Project documentation

- [Product requirements (PRD)](ParcelProof-PRD.md)
- [Software architecture (SAD)](ParcelProof-SAD.md)
- [Technical design (TDD)](ParcelProof-TDD.md)
- [Scope of work (SOW)](ParcelProof-SOW.md)
- [Roadmap](ParcelProof-Roadmap.md)
- [Data model](docs/DATA_MODEL.md)
- [Authentication](docs/AUTH.md)
- [Development plan](docs/DEVELOPMENT_PLAN.md)
- [Current state](.parcelproof/PROJECT_STATE.md)

---

**Developed by Mojammel Hosain Jesan** · [GitHub](https://github.com/dev-mojammel-hosain)

