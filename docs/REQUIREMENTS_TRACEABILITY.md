# REQUIREMENTS TRACEABILITY — ParcelProof

**Phase:** P01 · **Date:** 2026-12-24
**Baseline:** PRD v1.0, SAD v1.0, TDD v1.0, SOW v1.0 (23 December 2026)

This matrix connects every requirement to a test, a work package and a batch.
Nothing here is verified: **all rows are `PENDING` until a batch records
evidence.** The only completed item is the D01 baseline itself.

---

## 1. Product requirements R01–R12

| Req | Stage | Acceptance condition (PRD §3) | Test | WP | Batches | Status |
|---|---|---|---|---|---|---|
| R01 | Slice | Import order and payout CSV; reject non-BDT; show accepted, duplicate, historical, conflicting and invalid counts; a failed file cannot appear complete. | T01 | W02 | B09, B14 | PENDING |
| R02 | Slice | Accept verified delivery events; replaying a source ID with the same content changes nothing; conflicts visible. | T02 | W02 | B10, B14 | PENDING |
| R03 | Slice | Match by merchant, courier and consignment; require an unambiguous order; unmatched records separately searchable. | T03 | W02 | B11, B14 | PENDING |
| R04 | Slice | Select the effective fee agreement; signed difference from verified data; explain missing, net and separately invoiced terms. | T04 | W03 | B12 | PENDING |
| R05 | Slice | Recalculate on a late correction; retain old evidence; prevent execution of a stale action; proven by API test. | T05 | W03 | B13 | PENDING |
| R06 | V1 | Accept four writing styles; show predicted intent and extracted claims; analyst can correct model output. | T06 | W04 | B15, B16, B17 | PENDING |
| R07 | V1 | Filterable queue with owner, age, status, missing evidence, amount, urgency; drill into source revisions. | T07 | W05 | B18, B19 | PENDING |
| R08 | V1 | Generate a factual inquiry for a verified nonzero difference; edit and submit; reviewer sees exact text. | T08 | W05 | B20 | PENDING |
| R09 | V1 | Distinct authorized reviewer approves or rejects once; approvals expire; reasons recorded; bound to one draft and revision. | T09 | W05 | B21 | PENDING |
| R10 | V1 | Deliver approved inquiries to a local simulator with one receipt per action, preserved across replays and restarts. | T10 | W06 | B22 | PENDING |
| R11 | V1 | Show failed jobs, last safe error, next retry and recovery history; authorized reasoned replay. | T11 | W06 | B23 | PENDING |
| R12 | V1 | Export a redacted case history; show queue counts, unresolved exposure and processing health; export states its cutoff. | T12 | W06 | B24 | PENDING |

## 2. Success measures N01–N06

| Measure | Target (PRD §6) | Test | WP | Batches | Status |
|---|---|---|---|---|---|
| N01 · Correctness | 100% agreement with fixtures; zero unauthorized approvals, duplicate receipts or stale actions. | T13 | W07 | B25, B26 | PENDING |
| N02 · Reliability | Zero silently lost accepted events; all due jobs accounted for after restart. | T14 | W07 | B26 | PENDING |
| N03 · Performance | Case reads p95 < 500 ms; correction to new result within 15 s at p95 under the defined load. | T15 | W07 | B27, B29 | PENDING |
| N04 · Language | Macro-F1 ≥ 0.80 and dispute recall ≥ 0.90 on a locked test set; manual fallback if either fails. | T16 | W04 | B16 | PENDING |
| N05 · Access and privacy | Zero forbidden reads or writes; no raw messages, keys or contact data in logs, exports or workflows. | T17 | W07 | B05, B07, B28 | PENDING |
| N06 · Operability | Clean installation, restore and walkthrough reproducible. | T18 | W08 | B30 | PENDING |

## 3. Acceptance tests T01–T18

| Test | PRD | Required proof (TDD §11) | WP | Batches | Status |
|---|---|---|---|---|---|
| T01 | R01 | Reimport the same file, reject malformed headers and non-BDT rows, reconcile per-line counts after a crash. | W02 | B09, B14 | PENDING |
| T02 | R02 | Reuse an event ID identically and then with changed content; show duplicate and conflict paths. | W02 | B10, B14 | PENDING |
| T03 | R03 | Missing order, ambiguous references, valid association; no guessed link. | W02 | B11, B14 | PENDING |
| T04 | R04 | Exact minor units for both agreements, overpayment, zero, missing terms, partial approval, provisional settlement. | W03 | B12 | PENDING |
| T05 | R05 | Correct a submitted dispute; reject a stale API action; preserve both calculations; produce no receipt. | W03 | B13 | PENDING |
| T06 | R06 | Four-style benchmark, ambiguous extraction, model-offline path, saved reviewer correction. | W04 | B15, B16, B17 | PENDING |
| T07 | R07 | Queue filters, ageing, keyboard navigation, narrow screen, stale refresh warning. | W05 | B18, B19 | PENDING |
| T08 | R08 | Cite verified facts, freeze edited text, replacement invalidates the previous submission. | W05 | B20 | PENDING |
| T09 | R09 | Reject self-review, duplicate decisions, expired approvals and a stale browser tab; verify reason. | W05 | B21 | PENDING |
| T10 | R10 | Lose the success response, recover the receipt, race dispatch against correction, prove both orderings. | W06 | B22 | PENDING |
| T11 | R11 | 429, 5xx, abandoned lease and exhausted attempts; replay once with reason and trace. | W06 | B23 | PENDING |
| T12 | R12 | Summary counts and exported history match known cases; short and over totals separate. | W06 | B24 | PENDING |
| T13 | N01 | Monetary fixtures and the full concurrency suite; inspect unauthorized and duplicate counts. | W07 | B25, B26 | PENDING |
| T14 | N02 | Disable the webhook and error endpoint; restart; account for every committed event. | W07 | B26 | PENDING |
| T15 | N03 | Collect the defined latency and bulk run reports; preserve any miss. | W07 | B27, B29 | PENDING |
| T16 | N04 | Record test counts and scores; verify fallback is the default when either threshold fails. | W04 | B16 | PENDING |
| T17 | N05 | Cross-merchant IDs, roles, forged requests, external egress, sensitive-marker scans. | W07 | B05, B07, B28 | PENDING |
| T18 | N06 | Rebuild, rebind workflows, restore off-volume backup, run both reference paths in isolation. | W08 | B30 | PENDING |

## 4. SOW deliverables and milestones

| Item | Contents | Batches | Status |
|---|---|---|---|
| D01 · Specifications | PRD, SAD, TDD, SOW, PDF, zip | P01 (B00) | **PASS** (E-001) |
| D02 · Working slice | Single adapter, two CSV formats, trusted partial delivery, n8n processing, PostgreSQL, deterministic calculation | B09–B14 | PENDING |
| D03 · Language and desk | Local classifier, labelled data protocol, React queue, review path, role enforcement | B15–B21 | PENDING |
| D04 · Reliability | Six sanitized n8n exports, sandbox receipts, recovery queue, redacted history, release comparison | B22–B25 | PENDING |
| D05 · Handover | Setup and operations guide, fixture set, version manifest, backup exercise, screenshots, demo, known issues | B30 | PENDING |
| M0 · Baseline | Demo boundaries, fictional merchant, BDT rules, audience | B00 | **PASS** (assumed by baseline) |
| M1 · End of W03 | Import twice, recalculate after correction, demonstrate API rejection, retain evidence | B14 | PENDING |
| M2 · End of W05 | Same case with analyst and reviewer identities; uncertain message; rejection; expired review | B21 | PENDING |
| M3 · End of W07 | Failed-job recovery, lost response, race tests, privacy scan, model report | B29 | PENDING |
| M4 · End of W08 | Repeat setup and restoration, read limitations, record acceptance | B30 | PENDING |

## 5. SOW work packages and estimates

| WP | SOW estimate | Batches | Count |
|---|---|---|---|
| W01 · Foundation | 6–8 h | B01–B08 | 8 |
| W02 · Intake | 10–12 h | B09, B10, B11, B14 | 4 |
| W03 · Calculation | 14–18 h | B12, B13 | 2 |
| W04 · Language | 16–24 h | B15, B16, B17 | 3 |
| W05 · Operator desk | 18–26 h | B18–B21 | 4 |
| W06 · Recovery | 14–20 h | B22–B24 | 3 |
| W07 · Verification | 12–18 h | B25–B29 | 5 |
| W08 · Handover | 6–10 h | B30 | 1 |
| **Total** | **96–136 h** | **B00–B30** | **31** |

## 6. Review findings traced to batches

Findings are defined in `docs/ARCHITECTURE_REVIEW.md`; decisions in
`.parcelproof/DECISIONS.md`.

| Finding | Subject | Resolution | Batch that implements it |
|---|---|---|---|
| M-01 | Source slot undefined | D-014 | B04, B10 |
| M-02 | Courier absent from CSV contracts | D-015 | B09, B11 |
| M-03 | Ambiguity rules missing | D-016 | B11 |
| M-04 | Tables missing from TDD §3 | D-012 | B04 |
| M-05 | Three routes missing | D-024 | B11, B17, B23 |
| M-06 | Review urgency undefined | D-025 | B18 |
| M-07 | No ageing start column | D-013 | B04, B24 |
| M-08 | Grant matrix unwritten | D-012 | B02, B04 |
| M-09 | Gateway and certificate unnamed | D-008 | B06 |
| M-10 | Heartbeat monitor unowned | D-021 | B29 |
| M-11 | Egress deny mechanism unspecified | D-009 | B02, B07 |
| M-12 | Service credential matrix missing | — | B05 |
| M-13 | CSRF transport unspecified | — | B05 |
| M-14 | Retention selection rule | D-017 | B24 |
| M-15 | Staged rows need `parcel_ref` | — | B09 |
| M-16 | Ownership default | — | B18 |
| M-17 | Bengali font asset | D-019 | B18 |
| M-18 | CI definition | D-020 | B03 |
| M-19 | n8n runner container missing | D-002 | B07 |
| M-20 | Reason-code vocabulary | — | B03, B04 |
| C-01 | n8n 1.x assumptions in the TDD | D-002, D-023 | B07, B14 |
| C-02 | Execution saving vs failure reporting | D-011 | B23 |
| C-03 | Correction p95 vs sweep interval | — | B27 |
| C-04 | Memory target vs actual host | — | B27 |
| C-05 | Lead rights vs membership-only check | — | B05 |
| C-06 | Optional metrics vs required alerts | D-021 | B24, B29 |
| C-07 | Updating-evidence flag | — | B13, B18 |
| C-08 | One expiry clock | — | B20, B21 |
| C-09 | T05 without dispatch | — | B13, B22 |
| C-10 | Agreement count vs explanation | — | B12 |
| C-11 | Narrative vs numeric fixtures | — | B08, B12 |
| C-12 | W04 estimate vs missing dataset | — | B16 |

## 7. Verification status

| Statement | Status |
|---|---|
| R01–R12 verified | **None** — all PENDING |
| N01–N06 measured | **None** — all PENDING |
| T01–T18 executed | **None** — all PENDING |
| D02–D05 delivered | **None** — all PENDING |
| D01 delivered | **PASS** — baseline committed (E-001) |
| W01 enabler B01 (task runner, `doctor`) | **PASS** — E-002; closes no requirement |
| W01 enabler B02 (Compose, PostgreSQL 18.7, five identities) | **PASS** — E-003; closes no requirement; real `audit`/`source_events`/`receipts` permission checks carried to B04 |
| W01 enabler B03 (API skeleton, health, envelope, OpenAPI contract) | **PASS** — E-005; closes no requirement; readiness schema gate becomes binding in B04 |
| W01 enabler B04 (28 tables, migrations, invariants, privileges) | **PASS** — E-006; supports T17; closes M-04 and M-07; the schema enables T01–T18 but verifies none |
| W01 enabler B05 (auth, RBAC, CSRF, seeding, service scopes) | **PASS** — E-007; supports T09 and T17; closes M-12, M-13, S-12, S-14; enforces PRD §4 but verifies no acceptance test |
| Any test skipped or waived | **No** — a skipped test is unverified (TDD §11) |

## 8. B05 acceptance scenarios to tests

Policy-level proofs, on test-only probes where the business route belongs to a
later batch. None of them claims a future endpoint is verified.

| # | Scenario | Test |
|---|---|---|
| 01 | Successful login | `test_auth_login.py::test_01_*` (2) |
| 02 | Incorrect password | `test_02_wrong_password_is_refused_generically` |
| 03 | Unknown user | `test_03_unknown_user_is_refused_with_the_same_answer` |
| 04 | Disabled user | `test_04_disabled_user_cannot_sign_in` |
| 05 | Inactive membership | `test_05_inactive_membership_cannot_sign_in` |
| 06 | Successful logout | `test_auth_session.py::test_06_*` (2) |
| 07 | Revoked session | `test_07_a_revoked_session_is_refused_immediately` |
| 08 | Expired idle session | `test_08_*` (2: expiry and sliding) |
| 09 | Expired absolute session | `test_09_an_absolute_session_expires_after_eight_hours` |
| 10 | Session rotation after login | `test_10_session_rotates_at_login_and_the_old_token_is_dead` |
| 11 | Missing CSRF token | `test_auth_csrf.py::test_11_*` (2: header and cookie) |
| 12 | Invalid CSRF token | `test_12_*` (2: mismatch and cross-session) |
| 13 | Invalid request origin | `test_13_*` (2: foreign and absent) |
| 14 | Login throttling | `test_auth_throttle.py::test_14_*` (4) |
| 15 | Unauthorized role access | `test_authz_matrix.py::test_15_*` (matrix walk + 2 named) |
| 16 | Cross-merchant access denial | `test_16_*` (2) |
| 17 | Self-approval policy denial | `test_17_*` (2) |
| 18 | Valid service authentication | `test_service_auth.py::test_18_*` (2) |
| 19 | Invalid service authentication | `test_19_*` (3) |
| 20 | Revoked service credential | `test_20_a_revoked_credential_is_refused` |
| 21 | Incorrect service scope | `test_21_*` (2) |
| 22 | Service credential denied human approval | `test_22_a_service_credential_cannot_act_as_a_person` |
| 23 | Browser session denied service-only operations | `test_23_a_browser_session_cannot_use_a_service_route` |
| 24 | Secret and credential redaction | `test_auth_login.py::test_24_*` (2: response/log and stored row) |
| 25 | Authentication error-envelope consistency | `test_25_every_auth_failure_uses_one_envelope` |
| 26 | Idempotent identity seeding | `test_seed.py::test_26_*` (3) |
| 27 | Cookie security attributes | `test_27_cookies_are_secure_httponly_and_samesite` |
| 28 | Membership changes during an active session | `test_auth_session.py::test_28_*` (2) |
| 29 | Session expiry boundary conditions | `test_29_the_boundary_is_inclusive` |
| 30 | Authentication database failure handling | `test_auth_session.py::test_30_*` (2) |

When a batch passes, update the relevant row here, add the evidence reference
to `.parcelproof/DEVELOPMENT_LEDGER.md`, and change the batch status in
`docs/DEVELOPMENT_PLAN.md`.


