# PROJECT STATE — ParcelProof

**Last updated:** 2026-12-24 · **Phase:** P01 complete · **Revision:** see `git log`

## Headline

| Field | Value |
|---|---|
| Project | ParcelProof (specs call it Courier Dispute Desk) |
| Phase | **P01 — Project initialization and readiness audit: COMPLETE** |
| Next phase | Implementation, starting with batch **B01** |
| Baseline | D01 frozen (PRD, SAD, TDD, SOW, PDF, zip) — never edited |
| Code in repository | None yet (documentation baseline only) |
| Containers started | None |
| Dependencies installed | None |
| Remote repository | None (local git only) |
| Batches defined | 31 (B00–B30) |
| Batches passed | 1 (B00) |
| Batches blocked | 0 |
| Open decisions | 25 recorded in `DECISIONS.md` |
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
| Disk headroom | **Tight** | C: 17.47 GB free — Docker data lives on C: |
| Ports | Ready | 8443, 5678, 5432 free; 54321/54322/54324 owned by FlowForge |

## Deliverable status

| Deliverable | Work packages | Status |
|---|---|---|
| D01 · Specifications | — | **Complete** (baseline, frozen) |
| D02 · Working slice | W01–W03 | Pending |
| D03 · Language and desk | W04–W05 | Pending |
| D04 · Reliability | W06 | Pending |
| D05 · Handover | W08 (+W07 verification) | Pending |

## Work package status

| WP | Name | Batches | Status |
|---|---|---|---|
| W01 | Foundation | B01–B08 | PENDING |
| W02 | Intake | B09–B11, B14 | PENDING |
| W03 | Calculation | B12–B13 | PENDING |
| W04 | Language | B15–B17 | PENDING |
| W05 | Operator desk | B18–B21 | PENDING |
| W06 | Recovery | B22–B24 | PENDING |
| W07 | Verification | B25–B29 | PENDING |
| W08 | Handover | B30 | PENDING |

## Acceptance test status

T01–T18: **all unverified.** No test has been written, run or waived.

## Immediate next action

Execute **B01 — Task runner, `doctor` and repository skeleton**.

- Depends on: B00 (PASS).
- Needs no Docker, no database, no network.
- Deliverable: `scripts/task.mjs` with `doctor`, root `package.json` script
  aliases, `.editorconfig`, and a printed environment report that contains no
  secret values.

Before B01, resolve the two host actions in `BLOCKERS.md` that B02 needs:
free disk on `C:` (BLK-001) and decide on the local TLS trust approach
(BLK-003).
