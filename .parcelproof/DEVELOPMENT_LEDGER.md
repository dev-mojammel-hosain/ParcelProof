# DEVELOPMENT LEDGER — ParcelProof

Append-only record of every batch attempt. A row changes to `PASS` only when
the evidence column names a command, a date and an observed result.

Legend: `PENDING` · `IN_PROGRESS` · `BLOCKED` · `PASS` · `FAIL`

## Batch ledger

| Batch | Name | WP | Tests | Status | Evidence |
|---|---|---|---|---|---|
| B00 | Project initialization and readiness audit | P01 | — | **PASS** | E-001 |
| B01 | Task runner, `doctor`, repository skeleton | W01 | — | PENDING | — |
| B02 | Compose topology, PostgreSQL 18.7, five identities | W01 | — | PENDING | — |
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

## Failed attempts

| Date | Batch | What failed | Kept because |
|---|---|---|---|
| — | — | none | — |
