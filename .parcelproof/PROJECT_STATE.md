# PROJECT STATE — ParcelProof

**Last updated:** 2026-12-24 · **Phase:** P01 complete · B01 complete · **Revision:** see `git log`

## Headline

| Field | Value |
|---|---|
| Project | ParcelProof (specs call it Courier Dispute Desk) |
| Phase | **B01 — task runner, `doctor`, repository skeleton: COMPLETE** |
| Next phase | **B02 — Compose topology and PostgreSQL (blocked by BLK-001)** |
| Baseline | D01 frozen (PRD, SAD, TDD, SOW, PDF, zip) — never edited |
| Code in repository | Task runner, `doctor` probes and B01 tests (no dependencies installed) |
| Containers started | None |
| Dependencies installed | None (`node:test` only) |
| Remote repository | None (local git only) |
| Batches defined | 31 (B00–B30) |
| Batches passed | 2 (B00, B01) |
| Batches blocked | 0 open batches; B02 is gated by BLK-001 |
| Open decisions | 29 recorded in `DECISIONS.md` |
| Open blockers | 5 recorded in `BLOCKERS.md` |

## Readiness snapshot

| Area | State | Note |
|---|---|---|
| Host OS | Ready | Windows 11 Home 26300, x64, Asia/Dhaka |
| Git | Ready | 2.54.0; local repo initialised in P01 |
| Node.js / npm | Ready | v24.21.0 LTS (Krypton), npm 11.19.0 |
| Python / pip | Ready | 3.14.4 + `uv`; host Python is tooling only |
| Docker Desktop | Ready | 29.10.2, Compose v5.8.1, WSL2, 8 CPU, 7.677 GiB |
| PostgreSQL | **Absent on host** | Runs in Docker (`postgres:18.7`) |
| n8n | **Absent on host** | Runs in Docker (`n8nio/n8n:3.7.6` + runners) |
| Disk headroom | **Tight** | `C:` 17.45 GiB free — warns against the 20 GiB target |
| Ports | Ready | 8443, 5678, 5432 free; 54321/54322/54324 owned by FlowForge |

## Deliverable status

| Deliverable | Work packages | Status |
|---|---|---|
| D01 · Specifications | — | **Complete** (baseline, frozen) |
| D02 · Working slice | W01–W03 | IN_PROGRESS (W01 only) |
| D03 · Language and desk | W04–W05 | Pending |
| D04 · Reliability | W06 | Pending |
| D05 · Handover | W08 (+W07 verification) | Pending |

## Work package status

| WP | Name | Batches | Status |
|---|---|---|---|
| W01 | Foundation | B01–B08 | IN_PROGRESS — B01 PASS, B02–B08 pending |
| W02 | Intake | B09–B11, B14 | PENDING |
| W03 | Calculation | B12–B13 | PENDING |
| W04 | Language | B15–B17 | PENDING |
| W05 | Operator desk | B18–B21 | PENDING |
| W06 | Recovery | B22–B24 | PENDING |
| W07 | Verification | B25–B29 | PENDING |
| W08 | Handover | B30 | PENDING |

## Acceptance test status

T01–T18: **all unverified.** No acceptance test has been written, run or waived.
B01 added 47 unit and CLI checks for the task runner; they are batch tests, not
acceptance tests, and close no requirement.

## Immediate next action

Execute **B02 — Compose topology, PostgreSQL 18.7 and five identities**.

- Depends on: B01 (PASS).
- **Gated by BLK-001:** `C:` has 17.45 GiB free against a 20 GiB target. B01
  passes its own 10 GiB failure rule; B02 needs the 2.55 GiB shortfall resolved
  or the Docker disk image moved to `D:`.
- Also decide BLK-003 (local TLS trust) before B06.

Useful commands now available:

```powershell
npm run doctor                 # text report, exit 0 on this host
npm run --silent doctor -- --json
npm run test:b01               # 47 tests
```

