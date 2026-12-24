# ParcelProof | V1 development roadmap

**Planning snapshot · 24 December 2026 · Local sandbox · One active batch**

> **First demo at B14.** Import a courier statement twice, show a ৳100 shortfall, accept a correction and prove that the old approval fails. Keep both calculations in history. Send nothing.

P01 reports B00 passed at `167e2df` with evidence E-001, 30 pending batches and no executed acceptance tests. That is the starting point for this roadmap. Recheck the local ledger at every session. The batch count does not measure effort.

## 1. What to work on next

**B01 only · Task runner and environment checks · Cline**

1. Read `AGENTS.md`, the current project state, ledger and blockers, and the B01 entry in `docs/DEVELOPMENT_PLAN.md`. Confirm the folder is ParcelProof and preserve existing changes. If B01 has advanced, follow the current record.
2. Write failing checks for task dispatch, stable JSON, required-tool failures, unavailable ports, low disk space and secret removal. Use simulated inputs for failures. No need to fill a disk or occupy a port.
3. Implement the planned skeleton, `scripts/task.mjs` and placeholder-only `.env.example`. Use Node on Windows. Read local system and Docker status without pulling images, installing dependencies or changing running services.
4. Run both doctor commands below. Check the exit code immediately after each. Test an unknown task and an unimplemented task separately. Both must exit 2. Future tasks should name the relevant batch.
5. Save the redacted JSON and exit codes under `evidence/runs/`. Reference the run in the ledger, update project state and session log, then stop. If acceptance fails, record the actual failure and the next repair.

```powershell
npm run doctor
$LASTEXITCODE
npm run doctor -- --json
$LASTEXITCODE
```

**Expected on the reported host.** Both doctor commands exit 0 if conditions still match the audit. Check that the JSON is machine-readable. If npm prints a banner, also capture `npm run --silent doctor -- --json` for parsing. Expose presence flags only for secrets. A successful doctor run can still show a storage warning for B02.

## 2. Route from setup to release

Keep the existing B00–B30 numbering. Work packages group related work. Follow the dependencies in the local plan, especially where W02 resumes at B14 after W03. Ranges below group work for planning. The local plan assigns tasks within each range.

| Batches | Work | Owner and focus | Evidence required to move on |
|---|---|---|---|
| B00 | P01 | Baseline and repository audit | Reported PASS. Confirm E-001 in the ledger. |
| B01 | W01 | Cline builds the task runner | Check outputs, failure cases, redaction and exit codes. |
| B02–B05 | W01 | Cline sets up PostgreSQL, API health, migrations and roles | Clean startup, repeatable migrations and an access denial using the wrong role. |
| B06–B08 | W01 | Cline configures the local gateway, n8n and fixtures. You open the editor. | Local access works, outbound requests are denied and a repeatable fixture exists for P-1042. |
| B09–B11 | W02 | Cline builds intake and identity checks. You build WF01 and WF02 as their endpoints become ready. | Trace one import to the correct parcel. Keep duplicates, conflicts and unlinked events distinguishable. |
| B12–B13 | W03 | Cline implements calculation and revision checks. You connect the calculation branch. | Reproduce both fee modes. Prove that a correction invalidates a pending decision through the API. |
| B14 | W02 | Run the full first demo together | **M1** · T01–T05 recorded. Save the correction timeline and denied approval. |
| B15–B17 | W04 | You label examples and build WF03. Cline implements the model comparison and API. | T06 · Compare keywords and classifier, inspect misses by writing style and prove manual fallback. |
| B18–B21 | W05 | You review screen designs. Cline builds the React desk and browser tests. | **M2** · T07–T09. Show an uncertain message, frozen draft, rejection, expiry and blocked self-review. |
| B22–B24 | W06 | You build WF04–WF06. Cline supplies the receipt, recovery and reporting APIs. | T10–T12 · Lose a response, recover one receipt, replay a quarantined job and verify the exported history. |
| B25–B29 | W07 | Cline runs the fault suite. You review differences against expected results. | **M3** · T13–T17. Catch four planted faults, no false alarms on an unchanged run. Report performance, language and access results. |
| B30 | W08 | Rehearse the handover from a clean setup | **M4** · T18. Rebind all six exports, restore a backup, repeat both dispute paths and record the release decision. |

### Effort budget

| Finish | Additional focused hours | Cumulative hours |
|---|---:|---:|
| M1 · Working correction demo | 30–38 | 30–38 |
| M2 · Language and operator desk | 34–50 | 64–88 |
| M3 · Recovery and verification | 26–38 | 90–126 |
| M4 · Reproducible handover | 6–10 | 96–136 |

These are the SOW estimates. At **10 focused hours a week** alongside FlowForge, allow about **3–4 weeks for M1** and **10–14 weeks for V1**. At 20 hours a week, allow about 5–7 weeks for V1. Re-estimate after the first successful import using actual hours. Time spent waiting on decisions or participants is extra.

## 3. The first demo, step by step

Use fictional parcel **P-1042**. Test the two agreements in isolated runs. Until M1, use the API and n8n execution view. The browser desk comes later.

| Input | Expected outcome |
|---|---|
| Order ৳1,500 and approved partial collection ৳900 | With a ৳70 net deduction, expected payout is ৳830. Customer text cannot establish collection. |
| Provisional statement ৳730 | WAITING. No draft is allowed. |
| Final statement ৳730 | REVIEW. Show ৳100 short and submit a draft with its evidence revision. |
| Same statement delivered again | Count the duplicate. The revision and draft stay unchanged. |
| Correction to ৳830 | Withdraw the draft, recalculate and show MATCHED. Both calculations remain visible. |
| Attempt approval with the previous revision | Return HTTP 409, record the denial and prove no action or receipt was created. |
| Separate run with invoiced fees | Expected ৳900, reported ৳730, short ৳170. Missing or ambiguous terms block action. |

At B22–B24, add the second path. Commit a simulated receipt before the correction and lose its success response. Verify that recovery finds exactly one receipt and that the later correction preserves it.

## 4. How to share the work

**You own the n8n editor.** Build the nodes, wire credentials locally, run success and failure examples, inspect execution data and export each workflow. Cline owns the supporting services, fixtures, contract checks and replay tests. It can check or sanitize a copy of your export. Keep the original workflow under your control.

| Workflow | Hands-on checkpoint |
|---|---|
| WF01 · Intake | Trigger a private webhook twice. Explain why only one claim advances. |
| WF02 · Import and reconcile | Follow an import chunk, branch on the result and show a superseded calculation cannot overwrite a newer revision. |
| WF03 · Message triage | Send one ambiguous Banglish message and one request while the model is unavailable. Both must reach manual review. |
| WF04 · Simulated inquiry | Inspect the receipt lookup after a lost response. Confirm a stale action cannot send. |
| WF05 · Recovery | Miss one notification and demonstrate the scheduled sweep recovering the job. |
| WF06 · Failure reporting | Trigger an actual failure and inspect the redacted incident. Repeat with the incident endpoint unavailable. |

**Handoff rule.** When your turn arrives, Cline should provide the endpoint contract, a synthetic input, expected output, a negative case and the evidence needed. Pause that batch for your editor work. Resume the same batch for integration tests. Keep sanitized exports in `automation/n8n/` with binding instructions. Require real execution evidence before marking the workflow complete.

## 5. Resolve each blocker when it matters

| When | P01 item | Decision and proof |
|---|---|---|
| Before B02 and again before B07 | BLK-001 · Storage | The audit measured 17.47 GB free on C. The project targets 20 GB free before image work, a gap of 2.53 GB at that snapshot. B01 uses a separate failure threshold below 10 GB. Recheck the actual Docker storage drive. Resolve the shortfall with the owner and record the new measurement. No global prune or shared disk move as part of a batch. |
| Before B06 | BLK-003 · Local TLS | Decide how the sandbox certificate will be trusted. Record a successful local browser check. Get owner approval for any change to system trust. |
| Before B07 | BLK-005 · Task runners | Review D-002 against the chosen version and actual use of Code nodes. Prefer external runners for production-style isolation. Verify the selected images, configuration and private API connectivity. Retain the outbound deny test. |
| B15, before B16 | BLK-002 · Evaluation | Freeze 120 independent examples across four writing styles and five labels, six per combination. Keep related examples in one split. Require macro-F1 ≥ 0.80 and dispute recall ≥ 0.90 for enabled recommendations. Otherwise show manual mode and report the miss. |
| Before B21 | BLK-004 · Reviewer | For the demo, one operator may switch between distinct analyst and reviewer accounts. Test both denial and success. Record that the review was simulated. Independent review and a live pilot require distinct people. |

Do not touch FlowForge services, volumes, ports or secrets. Keep application data fictional. Record actual CPU and memory in B25–B29. The reported 7.677 GiB is a measurement to disclose alongside the test results.

## 6. How to stay on track

**One question decides what to do next.** Does this change help pass the current batch’s acceptance checks or remove a blocker for that batch? If neither applies, record one line in the existing session log and return to the batch.

- **Start** with `.parcelproof/PROJECT_STATE.md`, `.parcelproof/DEVELOPMENT_LEDGER.md`, `.parcelproof/BLOCKERS.md` and the relevant part of `docs/DEVELOPMENT_PLAN.md`. Resume incomplete work before selecting a new batch.
- **During** the session, keep one batch active. If it needs your n8n work, switch owners. If blocked, record the failing check, minimal repair and owner. Avoid jumping to another milestone.
- **Finish** with a short session entry and the next exact action. Only mark PASS with evidence. Keep failures and skipped checks visible. A missing safety test, unresolved integrity failure or failed restore holds release.
- **At milestones** review evidence, hours spent and any new risks. Use the existing ledger for status and decisions file for approved changes. This roadmap needs an edit only if scope or sequencing changes.

| Idea | Earliest review |
|---|---|
| ML experiments, Figma, dashboard polish | After M1, within their assigned W04 or W05 batches |
| Anomaly detection, AI failure explanations, retraining automation, courier rankings, reusable testing product | After M4. Keep the required W07 replay tests in V1. |
| Live merchant data, courier sends, real money, public hosting, multiple merchants | Separate approval and scope review. Keep all V1 actions simulated. |

### Copy into Cline for the next session

```text
Work only in ParcelProof. Read AGENTS.md, the current .parcelproof state,
ledger and blockers, and the B01 section in docs/DEVELOPMENT_PLAN.md.
If B01 already passed or the current records contradict this handoff,
report the discrepancy and stop. Otherwise execute B01 only.

Implement the repository skeleton, placeholder .env.example and Node task
runner with doctor. Test the failure paths first. Keep host and Docker
inspection read-only. No external calls, installs, pulls, service changes,
disk cleanup, workflow generation or changes to FlowForge or frozen specs.

Verify text and JSON doctor output, missing-tool and port failures, disk
thresholds, secret redaction and exit 2 for unknown and deferred tasks.
Keep B01's below-10-GB failure rule separate from the 20 GB readiness
target for B02 and B07. Report both results.

Save sanitized proof, update the existing ledger, project state and session
log, and report changed files, exit codes, blockers and one next action.
Stop before B02 even if B01 passes.
```

### Reuse after B01

```text
Resume ParcelProof. Check AGENTS.md, project state, ledger, blockers, and
the local development plan. State the current milestone, one active batch
and its required proof. Resume unfinished work first. If blocked, work only
on its direct blocker within existing permissions or report the exact
decision needed. Do not skip ahead. Keep FlowForge and frozen specs intact.

Execute only that batch. When manual n8n work is due, give me the nodes,
input, expected output, failure case and proof needed. Stop for my editor
work without marking PASS or generating the workflow. When I return with an
export, check the same batch against the local plan. Preserve the original.

Run the required checks, record actual outcomes and evidence in the existing
project files, and stop with one next action. Park unrelated ideas in one
line. Do not change the scope or claim results you could not verify.
```

**Reusable session close**

```text
Batch / result / focused hours
Proof path and command exit codes
Remaining blocker and owner
One next action
Deferred idea, if any
```

## Basis and limits

The project files use the original working title internally. This guide uses the ParcelProof name and leaves those files unchanged. Sources are the supplied P01 report, PRD sections 2–6, SAD sections 1–6, TDD sections 6–12 and SOW sections 2–5. The Windows checkout, image digests and E-001 were not independently inspected. Use the local repository for exact dependencies and current status.

Before container setup, check the [n8n Docker instructions](https://docs.n8n.io/hosting/installation/docker/), [database compatibility](https://docs.n8n.io/hosting/configuration/supported-databases-settings/), [PostgreSQL versions](https://www.postgresql.org/support/versioning/) and [task runner guidance](https://docs.n8n.io/hosting/configuration/task-runners/). PostgreSQL 18 is a supported choice. The compatibility list also includes 16 at the time of review. Recheck before pulling images.
