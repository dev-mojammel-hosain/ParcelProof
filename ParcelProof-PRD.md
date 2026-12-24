# Courier Dispute Desk — Product Requirements Document

**PRD · Version 1.0 · 23 December 2026 · Proposed baseline**

## 1. The decision a merchant needs to make

When a buyer says they paid for part of an order and the courier reports a different amount, an operator needs to decide whether to wait, request evidence or challenge the payout. The desk should make that decision understandable to a second person without reopening multiple spreadsheets.

> **Product promise.** For a single consignment, show what was collected, what was due, what the courier reported and which record would change the conclusion. Withdraw any outdated request before it can be approved.

### People and outcomes

| User | Work today | Success in the desk |
|---|---|---|
| Merchant operations analyst | Searches order sheets, customer messages and courier records. | Finds one chronological record, identifies a missing source and prepares a supported query. |
| Finance reviewer | Recalculates fees and checks corrections before contacting a courier. | Reproduces the calculation, sees the exact draft and approves only the current version. |
| Operations lead | Tracks unresolved claims and finds failed automations. | Sees ageing, blockers and recovery outcomes without editing n8n. |
| Developer maintaining the workflow | Diagnoses duplicates, bad inputs and incorrect language routing. | Can replay a failure against a sandbox and compare releases without sending a message. |

### Evidence and limits

[Courier operations work](https://dohaj.com/job-details/executive-courier-logistics-operations-galleria-footwear-372275) and [settlement responsibilities](https://bdjobs.com/h/details/1568209) identify real tasks. [Oversee](https://n8n.io/case-studies/oversee/) describes assembling evidence for human decisions. [Koralplay](https://n8n.io/case-studies/koralplay/) describes recovering failed work.

[EcomDrive](https://www.ecomdrivebd.com/features/cod-reconciliation) already advertises reconciliation. The hypothesis to test is whether operators still need a traceable explanation across conflicting records, especially when a correction arrives after review starts. No merchant interviews or business savings are claimed.

### Product boundary

The first named release is a local, single-merchant reference implementation using invented records, one courier adapter and Bangladeshi taka (BDT). It supports English, Bangla, Banglish and mixed messages. Cash on delivery is abbreviated COD. An inquiry can produce a simulated courier receipt. The product has no payment authority.

## 2. The reference dispute

**Case C-1042 · Order O-1042 · Parcel P-1042.** Use this fictional case in the walkthrough, automated tests and acceptance review. One taka is represented as 100 integer minor units. All values on this page are illustrative.

> “দুইটার মধ্যে একটা রেখেছি, ৯০০ টাকা দিয়েছি।” The customer reports keeping one item and paying ৳900. The Banglish equivalent is “duitar moddhe ekta rakhsi, 900 taka disi.”

| Step | New information | Required operator experience |
|---|---|---|
| 1 | Order total is ৳1,500. The message mentions ৳900. | Identify a possible partial delivery. Display the amount as claimed. Request independent confirmation. |
| 2 | A verified delivery event records an approved partial collection of ৳900. | Show the collection source. Under the example net agreement, deduct ৳70 and show expected payout ৳830. |
| 3 | Provisional statement shows ৳730. | Wait for the final statement. Display the provisional number separately. |
| 4 | Statement revision 2 finalizes ৳730. | Show a ৳100 shortfall. Link the order, collection, fee and payout. Offer a draft inquiry to the analyst. |
| 5 | A separate reviewer opens the submitted draft. A duplicate statement arrives. | Keep the case revision, decision and draft unchanged. Count the duplicate. |
| 6 | Statement revision 3 corrects the final amount to ৳830. | Withdraw the earlier draft immediately. Recompute, then display **Matched** and retain the old calculation. |
| 7 | The reviewer attempts approval from the old tab. | Reject it, record the attempt, show the new evidence and create no receipt. |

### A second path for acceptance

Replay a fresh case through step 5. Approve the current inquiry before any correction. The sandbox records one receipt. A later correction updates the discrepancy and preserves that receipt in history. The operator can see that the earlier inquiry used the previous evidence.

### The agreement changes the answer

If the courier invoices the fee separately, expected payout in step 2 is ৳900. A final ৳730 line is then ৳170 short. The demo must explain the difference. [Pathao’s partial delivery guidance](https://help.pathao.com/product-partial-delivery/) and [merchant terms clauses 3.23–3.27](https://www.pathao.com/terms-of-service-merchant/) motivate these scenarios. Real rates, file layouts and merchant agreements require individual verification.

## 3. Release scope and requirements

**Slice** means the first working demonstration. **V1** adds the complete review and reliability experience. Both use synthetic fixtures. Each requirement has a corresponding verification entry in TDD section 11.

| ID | Stage | Acceptance condition |
|---|---|---|
| R01 | Slice | Import order and payout CSV files. Reject non-BDT rows. Show accepted, duplicate, historical, conflicting and invalid row counts. A failed file cannot appear complete. |
| R02 | Slice | Accept independently verified delivery events. Replaying a source ID with the same content changes no business state. Conflicts are visible. |
| R03 | Slice | Match by merchant, courier and consignment. Require an unambiguous source order. Unmatched records are separately searchable. |
| R04 | Slice | Select the effective fee agreement and calculate a signed difference from verified data. Explain missing, net and separately invoiced terms. |
| R05 | Slice | Recalculate on a late correction, retain old evidence and prevent execution of a stale action. Demonstrate with an API test. |
| R06 | V1 | Accept messages in four writing styles, show predicted intent and extracted claims, and let an analyst correct model output. |
| R07 | V1 | Show a filterable queue with case owner, age, status, missing evidence, amount and review urgency. Drill into original source revisions. |
| R08 | V1 | Generate a factual inquiry for a verified nonzero difference. Analysts can edit and submit it. The reviewer sees the exact submitted text. |
| R09 | V1 | A distinct authorized reviewer can approve or reject once. Approvals expire, record reasons and bind to one draft and evidence revision. |
| R10 | V1 | Deliver approved inquiries to a local simulator with one receipt per action. Preserve the receipt across replays and restarts. |
| R11 | V1 | Show failed jobs, their last safe error, next retry and recovery history. Permit an authorized, reasoned replay after exhaustion. |
| R12 | V1 | Export a redacted case history and show queue counts, unresolved exposure and processing health. The export identifies its cutoff time. |

**Scope exclusions.** No real transfers, refunds, bank connections, courier messages, live inbox credentials, customer scoring, legal decisions, public signup or billing. Multi-courier workflows, production hosting and voice notes require a later scope decision.

## 4. Rules, roles and edge cases

### Which evidence counts

A message can prompt investigation. Only trusted order data can identify the transaction. An authorized collection record establishes what was collected. The agreement effective at delivery determines the deduction. A finalized line establishes what was reported paid. The desk does not certify that money reached a bank.

| Situation | Product response |
|---|---|
| Message without a trusted order association | Keep it in **Unlinked**. A suggested ID never grants access to a parcel. Ask for the verified association. |
| Missing agreement, overlapping agreements, unsupported return, denied partial delivery or conflicting records | Explain the blocker. No actionable amount or inquiry. An authorized corrected source is required. |
| Partial approval pending, provisional line or missing payout | Show **Waiting** and the missing evidence. Age the record without treating missing money as zero. |
| Expected and reported amounts equal | Show **Matched**. Retain linked claims and earlier revisions. A subsequent correction can reopen the case. |
| Final amounts differ | Show **Review**. Distinguish shortfall from overpayment and keep the amounts separate in analytics. |
| Duplicate, outdated or revised line | Ignore identical repeats, retain older versions as history and recompute only when effective evidence changes. |
| One payout spans multiple parcels without allocation | Hold for an itemized statement. Never divide the total by guesswork. |

### Who can do what

| Capability | Analyst | Reviewer | Lead | Maintainer |
|---|---|---|---|---|
| Read assigned merchant’s evidence | Yes | Yes | Yes | Health metadata only |
| Import, assign, annotate, correct intent | Yes | No | Yes | No |
| Prepare and submit drafts | Yes | No | Yes | No |
| Approve or reject another person’s draft | No | Yes | No | No |
| Export redacted history | No | Yes | Yes | No |
| Inspect jobs and request controlled replay | No | No | Yes | Yes |

Use separate test identities for the analyst and reviewer. One person may play both roles in a recorded demonstration by switching accounts. That exercise verifies software controls only. A pilot needs distinct people. Service credentials cannot approve a draft or impersonate a reviewer.

## 5. What the operator sees

The interface opens on the exceptions needing attention. Every screen shows the selected merchant, **Sandbox**, the last successful refresh and an explicit stale-data warning if refresh fails. Show absolute times in Asia/Dhaka and include UTC in exported evidence.

| Screen | Main interaction | Empty, failure and recovery behavior |
|---|---|---|
| Import history | Select file type, preview headers, confirm import and inspect row outcomes by line. | Explain rejected headers before submission. On an interrupted batch, show committed rows and resume safely. |
| Work queue | Filter by state, owner, blocked reason, date and search by exact consignment. Sort oldest first by default. | Distinguish no exceptions from a failed fetch. Keep filters on return and offer reset. |
| Case detail | Show verified collection, deductions, expected, reported and signed difference. Select any value to reveal its source revision. | Render unknown values as “Awaiting evidence”. Highlight the changed field when a new revision arrives. |
| Message review | Compare original and normalized text, predicted issue and extracted amounts. Mark a reason for corrections. | When uncertain or offline, send to manual review and keep calculations available. |
| Review inbox | Show the frozen inquiry, submitter, source differences and expiry. Confirm a decision in a second step. | Disable stale actions. Explain why an approval failed and link to the latest version. |
| Health and audit | Inspect ageing, receipts, quarantine and retry history. Export a scoped case timeline. | Show the cause and owner of failed work. A replay requires a reason and confirmation. |

### Copy for a high-risk interaction

> **The courier corrected this payout.** The statement changed from ৳730 to ৳830. The earlier ৳100 discrepancy is resolved. This draft is no longer valid. View the current evidence.

### Accessibility and privacy

Support keyboard operation, visible focus, meaningful field labels and a readable Bengali typeface. Pair colour with text and preserve original digits next to normalized values. At 390 px width, prioritize the difference and blocking reason above the timeline. Avoid animation that obscures amounts. Respect reduced motion. Test the key review path against [WCAG 2.2](https://www.w3.org/TR/WCAG22/) AA criteria and record any gaps.

## 6. Success measures and release decisions

All numbers below are proposed targets. Record actual values, sample sizes and limitations in the release evidence. The technical checks establish readiness for a demonstration. Commercial claims require a separate field study.

| ID | Target | How to verify |
|---|---|---|
| N01 · Correctness | 100% agreement with explicit monetary fixtures. Zero unauthorized approvals, duplicate receipts or stale actions. | Run both fee modes, delayed corrections and concurrent requests. Any failure blocks release. |
| N02 · Reliability | Zero silently lost accepted events. All due jobs accounted for after restart. | Reconcile source IDs to processed, scheduled, blocked or quarantined records after the fault suite. |
| N03 · Performance | Case reads p95 below 500 ms. A single corrected parcel reaches its new result within 15 seconds at p95 under the defined normal load. | Use the TDD section 10 workload. Report outage recovery and bulk performance separately. |
| N04 · Language | Target macro-F1 of at least 0.80 and dispute recall of at least 0.90 on a locked test set. | Compare with keyword rules by writing style. If either target fails, keep suggestions off by default and publish the miss. |
| N05 · Access and privacy | Zero forbidden reads or writes in the permission suite. No raw messages, keys or contact data in logs, exports or shared workflows. | Run negative access tests and scan artifacts with seeded markers. |
| N06 · Operability | Clean installation, restore and guided walkthrough are reproducible. | Rehearse the documented steps on a clean environment, verify results and time the exercise. |

### Validate with operators

Invite three multi-courier merchants before committing to a real integration. Ask each to reconstruct their last disputed parcel without sharing customer data. Record systems used, evidence gaps, time spent and who approves a challenge. Validate whether corrections arrive as replacements, new lines or end-of-cycle adjustments.

A later read-only study should compare at least 20 paired, authorized cases with alternating task order. Aim for 25% less median handling time with no increase in missed discrepancies. Report inconclusive results honestly. Pause expansion if existing tools solve the problem or records cannot support reliable matching.

**Decision owners.** The product owner decides whether to pursue a pilot. A merchant representative validates the fee interpretation and data access. Engineering owns the release evidence. The SOW defines handover and change control.
