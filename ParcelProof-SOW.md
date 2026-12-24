# Courier Dispute Desk — Statement of Work

**SOW · Version 1.0 · 23 December 2026 · Proposed baseline**

## 1. Purpose and deliverables

**Project owner.** The portfolio owner reviews scope and acceptance. This planning document assumes one developer with access to an existing computer. No merchant, contractor, billing arrangement or production launch is implied.

The work will demonstrate how a merchant can investigate a cash-on-delivery disagreement, approve a simulated inquiry and recover safely when evidence changes. The release must be reproducible by another developer without live accounts or paid model calls.

### Delivery baseline

| Deliverable | Contains | Acceptance evidence |
|---|---|---|
| D01 · Specifications | PRD, SAD, TDD and this SOW, with consistent scope and traceable tests. | Review the reference case, architecture boundaries, assumptions and test matrix. |
| D02 · Working slice | Single adapter, two CSV formats, trusted partial-delivery event, n8n processing, PostgreSQL and deterministic calculations. | Record the corrected case and stale API denial. Provide T01–T05 evidence. |
| D03 · Language and desk | Local classifier, labelled data protocol, React case queue, review path and role enforcement. | Benchmark and visible manual fallback, accessible walkthrough and T06–T09 evidence. |
| D04 · Reliability | Six sanitized n8n exports, sandbox receipts, recovery queue, redacted history and release comparison tests. | Run fault scenarios and show T10–T17 results, including observed limitations. |
| D05 · Handover | Setup and operations guide, fixture set, version manifest, backup exercise, screenshots, short demo and known issues. | A clean-environment rehearsal and T18 report with resolved deviations or explicit exceptions. |

### Excluded work

Live courier integrations, real messages or money movement, customer data migration, paid hosting, multi-tenant operations, 24-hour support and compliance certification are outside the baseline. A live read-only pilot has its own prerequisites in section 5. A public showcase can use a sanitized recording. Deployment to a public URL is a separate decision.

**Current status.** This set supplies D01 for review. The implementation, benchmark and deployment evidence in D02–D05 remain planned.

## 2. Work breakdown and estimates

Estimates cover focused development, tests and handover for one developer who knows React and Python and is learning n8n. They exclude waiting for external participants, hardware purchases, scope changes and a real pilot. Hours are planning ranges. Re-estimate after the first successful import.

| Work | Dependency | Tasks and completion evidence | Hours |
|---|---|---|---|
| W01 · Foundation | D01 review | Initialize repository and Compose, roles, version locks, migrations, API health, egress restrictions and fixture builder. Prove a clean startup. | 6–8 |
| W02 · Intake | W01 | Implement staging, source identity, delivery input, case matching, WF01, WF02 and minimal polling. Run T01–T03. | 10–12 |
| W03 · Calculation | W02 | Implement fee rules, correction invalidation, a minimal draft and guarded API decision path. Run T04–T05 with no dispatch. | 14–18 |
| W04 · Language | W02 | Prepare training and independent examples, compare baselines, implement WF03, manual handling and model metadata. Run T06. | 16–24 |
| W05 · Operator desk | W03, W04 | Build queue, case detail, review inbox, scoped access, approval expiry and browser tests. Extend the slice API. Run T07–T09. | 18–26 |
| W06 · Recovery | W05 | Complete WF04–WF06, mock dispatch, retry and quarantine handling, exports and health view. Run T10–T12. | 14–20 |
| W07 · Verification | W06 | Run concurrency, performance, ML, security and outage suites. Run paired replay and the four fault checks in TDD section 12. Run T13–T17. | 12–18 |
| W08 · Handover | W07 | Perform fresh install and restore, check version compatibility, produce walkthrough, evidence index and limitations. Run T18. | 6–10 |

### Planning totals

- **W01–W03** take an estimated **30–38 hours**. Complete the reference correction through the API and n8n before building the full desk.
- **W04–W08** add **66–98 hours**. The benchmark and operator experience account for the largest uncertainty.
- **V1 totals 96–136 hours**, or approximately 5–7 weeks at 20 focused hours per week. The estimate includes the slice once. A separate 15% contingency would bring the planning envelope to approximately 111–157 hours after rounding up.

## 3. Milestones, accountability and cost

| Review point | Owner | Demonstration required to move on |
|---|---|---|
| M0 · Baseline | Product owner | Confirm demo boundaries, fictional merchant, BDT rules and intended audience. Record changes before using real data. |
| M1 · End of W03 | Developer | Import twice, recalculate after correction, demonstrate API rejection and retain the evidence trail. |
| M2 · End of W05 | Product owner and developer | Walk the same case using analyst and reviewer identities. Show an uncertain message, a rejection and an expired review. |
| M3 · End of W07 | Developer and reviewer | Inspect the failed-job recovery, lost response, race tests, privacy scan and model report. Accept a documented fallback if applicable. |
| M4 · End of W08 | Product owner | Repeat setup and restoration, read known limitations and record acceptance against the release revision. |

### Responsibilities

- **Product owner** maintains priorities, decides scope changes, approves external access and accepts or returns deliverables. The developer can fill this role in a personal project.
- **Developer** implements the design, writes and runs tests, maintains the evidence register, removes secrets and rehearses recovery. AI-assisted code is reviewed under the same checks.
- **Reviewer** checks calculations, usability and negative cases. In the demo, use separate accounts. Any claim of independent review must identify an actual second participant with their agreement.
- **Merchant representative** is a future validation role. The representative would confirm payout terms, file semantics, redaction and acceptable pilot boundaries. Nobody has been assigned or contacted.

### Budget assumptions

The target is **no incremental subscription fees for the local demonstration** using existing hardware, local inference and self-hosted tools. Developer time, electricity, storage and connectivity have costs. No service credit, domain, external API, hosting budget, paid model or fee commitment has been assumed.

Before optional spending, record expected recurring and one-off cost, owner, spending limit and cancellation method. Review the [n8n software license](https://github.com/n8n-io/n8n/blob/master/LICENSE.md) before changing the distribution or hosting model. Any vendor accounts and uploaded data remain outside this SOW unless explicitly added.

## 4. Acceptance, evidence and changes

### Acceptance rehearsal

1. Start a clean sandbox. Seed a fictional merchant and distinct operator accounts. Test each agreement mode in a separate run. Verify the gateway cannot reach a real courier.
2. Load the reference order, approved collection and provisional statement. Verify that the provisional record cannot generate an inquiry. Finalize ৳730, reproduce the ৳100 difference and submit a draft.
3. Submit a duplicate and then the correction. Attempt approval from the old tab. Verify denial, a matched case, both calculations in history and zero simulated receipts for the old action.
4. Start a separate short-paid case. Approve it and inject a timeout after the mock receipt commits. Recover, verify one receipt and then process a correction. Check that history remains intact.
5. Show an unavailable model, a quarantined job and a controlled replay. Export the redacted timeline. Inspect latency, access and language reports and finish with an isolated restore.

### Release disposition

| Finding | Required response |
|---|---|
| Critical integrity, authority or privacy failure | Stop dispatch, preserve evidence, repair and repeat the affected tests plus the complete safety suite. No waiver for release. |
| Workflow cannot complete, data is unaccounted for or restore fails | Hold the affected milestone. Provide a reproducer and repeat the failed path after correction. |
| Language target missed | Default to manual handling, report measured scores and disable model recommendations. Accept only the clearly labelled manual configuration. |
| Noncritical performance or presentation miss | Record the measured result, impact, owner, proposed correction and product owner decision. Disclose any accepted limitation in the handover. |

### Change record and sign-off

Each proposed change must identify the current requirement, requested behavior, reason, affected contracts, privacy and cost impact, revised hours, migration or rollback plan and tests. The owner records accept, defer or decline. Version the changed documents together. A new channel or financial action triggers a scope review.

The sign-off record contains the release revision, artifact list, T01–T18 results, open deviations, reviewer, decision and date. **No implementation sign-off is recorded at this stage.** A missing test remains unverified. A clean demonstration alone cannot override a failing safety test.

## 5. Risks, handover and pilot boundary

| Risk | Early signal | Mitigation and owner |
|---|---|---|
| The problem is already solved | Merchants can show complete explanations for corrected claims. | Product owner interviews three operators before funding live integration. Reconsider the gap using their evidence. |
| Exports lack stable line identities | Same parcel has several unrelated payout rows. | Developer quarantines ambiguous lines and requests a sample mapping before adding a new adapter. |
| Wrong fee model | Calculations differ systematically by the courier charge. | Lead checks the effective agreement. Developer replays both fee-mode fixtures. |
| False confidence on Banglish | High aggregate score but missed disputes on one writing style. | Developer publishes slice metrics, routes uncertainty to a person and freezes an independent set. |
| Repeated or outdated inquiry | Old tab accepts a correction or retry generates another receipt. | Maintainer disables dispatch and runs forced ordering and lost-response tests. |
| Solo development expands | Language work, interface or connectors delay the correction demo. | Owner protects W01–W03, asks for new estimates and defers extras outside V1. |
| Sensitive data reaches the portfolio | Logs, screenshots or exports expose a private value. | Developer uses fictional sources, runs marker scans and reviews the final package before sharing. |

### Handover package

Deliver the source tree, dependency locks, migration history, sanitized n8n exports, binding guide, synthetic fixtures, benchmark manifest, data dictionary, setup instructions, recovery runbook and test reports. Include a short walkthrough showing a correction during approval, a successful receipt and the failure-recovery path. Keep trace evidence separate from public screenshots.

During acceptance, fix reproducible defects against the agreed scope and rerun affected checks. Following handover, record new feature requests and maintenance as separate work. This plan creates no support retainer, uptime promise or transfer of third-party rights.

### What must change before a pilot

Obtain explicit permission from a merchant, confirm their current fee agreement, arrange redacted sample access and agree retention, sample size and success criteria. Restrict the pilot to read-only comparison. Define a stop procedure for unexpected disclosure or side effects. Record operator feedback, error rates and handling time. A separate decision is required for each live integration, automated send or financial capability.
