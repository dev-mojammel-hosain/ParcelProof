# ParcelProof

**A local-first cash-on-delivery dispute desk for a single fictional merchant.**

ParcelProof helps a merchant operations analyst answer one question about one
parcel: *what was collected, what was due, what did the courier report, and
which record would change the conclusion?* When new evidence arrives while a
review is open, the desk withdraws the outdated request before it can be
approved.

The specification set in this repository calls the same product
**Courier Dispute Desk**. Both names refer to this project.

> **Status: B01 complete — task runner and environment doctor.**
> No application service, database, workflow, model or container exists yet.
> Batches B02–B30 are planned in `docs/DEVELOPMENT_PLAN.md`.

---

## What exists today

| Path | Purpose |
|---|---|
| `ParcelProof-PRD.md` | Product requirements — behaviour, roles, screens, measures |
| `ParcelProof-SAD.md` | Software architecture — boundaries, trust, guarantees |
| `ParcelProof-TDD.md` | Technical design — schemas, contracts, workflows, tests |
| `ParcelProof-SOW.md` | Statement of work — deliverables, work packages, acceptance |
| `ParcelProof-Specifications.pdf` | Frozen PDF copy of the four documents |
| `ParcelProof-v1.0.zip` | Frozen archive of the same four documents (duplicate) |
| `AGENTS.md` | Working agreement, conventions and hard rules for contributors |
| `docs/ENVIRONMENT_AUDIT.md` | What the host actually has, and what it lacks |
| `docs/ARCHITECTURE_REVIEW.md` | Findings, contradictions, risks and version proposals |
| `docs/DEVELOPMENT_PLAN.md` | 31 dependency-ordered development batches |
| `docs/REQUIREMENTS_TRACEABILITY.md` | R01–R12 → T01–T18 → W01–W08 → batches |
| `docs/DATA_MODEL.md` | Schema, ER diagram, data dictionary, privilege matrix, recovery |
| `docs/AUTH.md` | Authentication, session lifecycle, capability matrix, service scopes |
| `.parcelproof/` | Project state, ledger, decisions, blockers, session log |
| `scripts/task.mjs` | Cross-platform task runner; `doctor` (B01) through `seed` (B05) |
| `services/api/` | FastAPI service: health, error envelope, trace IDs, JSON logs, auth (B03, B05) |
| `infra/` | Compose topology, PostgreSQL init, API Dockerfile |
| `contracts/` | Generated `openapi.json` and `reason-codes.json`, diffed by `check` |
| `tests/b01/` | 45 task-runner and environment checks (`node:test`, no dependencies) |
| `tests/b02/` | 54 database and topology checks |
| `tests/b03/` | 41 contract, image, topology and secret-leak checks |
| `tests/b04/` | 25 migration, invariant and privilege checks |
| `tests/b05/` | 5 seeder task checks |
| `evidence/runs/` | Sanitised run evidence: doctor JSON, exit codes, TAP output |
| `package.json` | Script aliases only — no host runtime dependencies |

The four specification documents, the PDF and the zip are **frozen baseline
D01** and are never edited.

## The reference case

| Item | Value |
|---|---|
| Case / order / parcel | `C-1042` / `O-1042` / `P-1042` |
| Buyer | `B-40` |
| Currency | BDT, stored as integer minor units (৳1 = 100) |
| Order total | ৳1,500 (`150000`) |
| Claimed and collected | ৳900 (`90000`), partial delivery approved |
| Net fee agreement | ৳70 (`7000`) → expected payout ৳830 (`83000`) |
| Provisional statement | ৳730 (`73000`) → waiting, no inquiry |
| Finalised statement v2 | ৳730 → **Review**, shortfall ৳100 (`10000`) |
| Correction v3 | ৳830 → **Matched**; earlier draft withdrawn; stale approval denied |
| Separate-invoicing variant | Fee invoiced separately → expected ৳900, shortfall ৳170 |

## What the system will be

```
Browser ──▶ gateway + React desk (loopback :8443, local TLS)
                │
                ▼
           FastAPI case service ──▶ PostgreSQL (app DB + n8n DB)
                │                        ▲
                ├──▶ local inference      │  sandbox receipt ledger
                └──▶ n8n workflows ───────┘  (WF01–WF06, private network)
```

- **FastAPI** owns identity, validation, the case record, monetary rules and
  audit. It is the only application write path.
- **PostgreSQL** holds durable state, jobs, receipts and the immutable audit.
- **n8n Community Edition** orchestrates intake, reconciliation, message
  triage, simulated dispatch, recovery sweeps and failure reporting.
- **A local classifier** proposes an intent and extracted claims. It never
  establishes identity, fee, payout or authority.
- **A sandbox receipt ledger** records simulated inquiries only. There is no
  payment authority and no real courier connection.

## Isolation

ParcelProof runs as its own Docker Compose project with its own networks,
volumes, databases, roles and secrets. It never shares a network, volume,
database or port with FlowForge or any other project on this host.

| Resource | ParcelProof | Reserved by another local project |
|---|---|---|
| Compose project | `parcelproof` | `flowforge` |
| Networks | `parcelproof_edge`, `parcelproof_internal` | `flowforge-loopback`, `flowforge_default` |
| Volumes | `parcelproof_pgdata`, `parcelproof_n8ndata`, `parcelproof_n8nstorage` | `supabase_*_FlowForge` |
| Host ports | 8443, 5678 (loopback) | 54321, 54322, 54324 |
| Databases | `parcelproof`, `n8n` (inside ParcelProof's own PostgreSQL) | Supabase `postgres` |

## Roadmap

| Stage | Work packages | Deliverable | Status |
|---|---|---|---|
| Baseline | D01 | Specifications, P01 audit and plan | **Complete** |
| Foundation | W01 (B01–B08) | Task runner, database, API skeleton and contract, schema, auth, gateway, n8n, fixtures | **In progress** — B01–B05 PASS |
| Slice | W01–W03 | Import, verified delivery, deterministic calculation, correction invalidation | Pending |
| Language and desk | W04–W05 | Local classifier, queue, case detail, review path, roles | Pending |
| Reliability | W06 | Workflows WF04–WF06, receipts, recovery, exports | Pending |
| Verification | W07 | Concurrency, performance, ML, security, outage suites | Pending |
| Handover | W08 | Clean install, restore rehearsal, walkthrough, evidence index | Pending |

## Getting started

Available now (B01 + B02 + B03 + B04 + B05):

```powershell
npm run doctor                        # environment and port report, no secrets
npm run --silent doctor -- --json     # same, machine-readable
npm run doctor -- --db                # adds the live database section
npm run --silent init-env             # generate .env (refuses to overwrite)
npm run up                            # start the parcelproof stack (db + api)
npm run down                          # stop it; volumes are never removed
npm run migrate                       # apply Alembic migrations; records the revision
npm run migrate -- --check            # head / applied / expected consistency
npm run seed                          # sandbox identities and service credential
npm run seed -- --check               # report identities without writing
npm run check                           # lint, format, pytest, contract diff
npm run check -- --contract             # contract drift gate
npm run check -- --update               # regenerate contracts/*.json
npm run test:b01                        # 45 task-runner checks
npm run test:b02                        # 54 database and topology checks
npm run test:b03                        # 41 contract and image checks
npm run test:b04                        # 25 migration, invariant and privilege checks
npm run test:b05                        # 5 seeder task checks
```

Exit codes: `0` all checks pass, `1` a check failed, `2` usage error or task not
implemented. Tasks from later batches (`workflows`, `e2e`, …) exit 2 and name the
batch that will implement them.

The API is reachable only on the project's internal network — no host port is
published until the gateway lands in B06. Inside the network it serves
`GET /health/live`, `GET /health/ready`, `/openapi.json`, `/docs` and the
`/v1/auth/*` endpoints. All Python (lint, tests, contract export) runs inside the
pinned 3.13 image, so nothing is installed on the host.

A browser cannot sign in yet: the session cookie is `Secure`, so it is only sent
over HTTPS, and the local gateway arrives in B06. `npm run seed` puts the four
sandbox passwords in the git-ignored `.env`; `docs/AUTH.md` explains the flow,
the capability matrix and how to revoke a session or a credential.

`doctor` reports tools, the three required ports, free space on the Docker
drive, the containers it can see, and whether each secret is set — never a
value. It fails below 10 GiB free and warns below the 20 GiB advisory target;
a separate `readiness` section applies the per-batch gates from D-030.

`up` refuses to run unless the compose project resolves to `parcelproof`, the
env file holds real secrets, and free space meets the current stage floor
(15 GiB for B02).

## Documentation map

- Start here: `AGENTS.md` → `.parcelproof/PROJECT_STATE.md`
- Why the design is what it is: `docs/ARCHITECTURE_REVIEW.md` and
  `.parcelproof/DECISIONS.md`
- What is blocked: `.parcelproof/BLOCKERS.md`
- What to build next: `docs/DEVELOPMENT_PLAN.md`
- How requirements map to tests: `docs/REQUIREMENTS_TRACEABILITY.md`
- What the machine can do: `docs/ENVIRONMENT_AUDIT.md`

## Boundaries

No real transfers, refunds, bank connections, courier messages, live inbox
credentials, customer scoring, legal decisions, public signup or billing.
Multi-courier workflows, production hosting and voice notes need a separate
scope decision. The demo uses invented records only.
