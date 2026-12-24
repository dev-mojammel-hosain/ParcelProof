# AGENTS.md — working agreement for ParcelProof

This file is the operating contract for any human or AI agent that changes this
repository. Read it before touching code.

## 1. What this project is

**ParcelProof** is the project name. The specification set in the repository
root calls the same product **Courier Dispute Desk**. Both names refer to one
system. The four specification documents are the source of truth:

| File | Role | Authority |
|---|---|---|
| `ParcelProof-PRD.md` | Product behaviour, roles, screens, measures | Behaviour |
| `ParcelProof-SAD.md` | Component boundaries, trust, guarantees | Architecture |
| `ParcelProof-TDD.md` | Schemas, contracts, workflows, tests | Implementation contract |
| `ParcelProof-SOW.md` | Deliverables D01–D05, work packages W01–W08, acceptance | Scope and evidence |

Precedence when two documents disagree: **PRD → SAD → TDD → SOW**. If a conflict
cannot be resolved by precedence, record it in `.parcelproof/BLOCKERS.md` and
propose a decision in `.parcelproof/DECISIONS.md`; do not silently pick one.

## 2. Hard rules

1. **Never edit the four specification documents, the PDF, or `ParcelProof-v1.0.zip`.**
   They are frozen baseline D01. Disagreements become decisions or blockers.
2. **Never claim a result you did not observe.** A batch is `PASS` only with
   recorded evidence (command, output, revision). Otherwise it stays `PENDING`.
3. **Never mark a test as passed, skipped or waived by inference.** A skipped
   test is unverified, per TDD §11.
4. **No secrets in the repository.** No credentials, tokens, keys, cookies or
   real customer data in code, fixtures, logs, exports, workflow JSON or
   screenshots. Use `.env` (git-ignored) plus `.env.example` placeholders.
5. **Fictional data only.** The reference case is `C-1042 / O-1042 / P-1042`,
   buyer `B-40`, merchant fixture. Amounts are integer minor units (BDT × 100).
6. **No global installs and no host-level services.** Everything runs in Docker
   or as a local Node/Python tool invoked through the task runner.
7. **Do not touch other projects.** FlowForge and its Supabase containers,
   networks (`flowforge-*`), volumes (`supabase_*_FlowForge`) and ports
   (54321/54322/54324) are out of bounds. Never run `docker system prune`,
   `docker compose down` outside this project, or any command that stops or
   removes a container you did not create.
8. **Do not open, push to or depend on a remote repository.** This project is
   local-only. `git` is used for local history and rollback.
9. **No network egress at runtime.** The sandbox must not reach a real courier,
   a real bank, a hosted model or a font CDN. External calls belong to build
   time only, and are pinned by digest.
10. **The application is the only write path.** n8n, the model and the browser
    never calculate money or write business state directly.

## 3. Working method

Work in the batches defined in `docs/DEVELOPMENT_PLAN.md`. For each batch:

1. Confirm dependencies are `PASS`; if not, stop and record a blocker.
2. Re-read the cited specification sections. Quote them in the batch notes when
   the wording drives a design choice.
3. Write the failing test first (TDD §1.4), then the smallest implementation
   that passes.
4. Run the batch's verification commands exactly as written.
5. Append evidence to `.parcelproof/DEVELOPMENT_LEDGER.md` and update
   `.parcelproof/PROJECT_STATE.md`.
6. Record every new architectural choice in `.parcelproof/DECISIONS.md`
   (context → decision → consequences → revisit condition).
7. Update `docs/REQUIREMENTS_TRACEABILITY.md` when a requirement or test moves.

### Status vocabulary

Use only these values, everywhere:

`PENDING` · `IN_PROGRESS` · `BLOCKED` · `PASS` · `FAIL`

`PASS` requires: the command, the date, the revision and the observed result.

### Session boundaries

Start each session by reading `.parcelproof/PROJECT_STATE.md` and the tail of
`.parcelproof/SESSION_LOG.md`. End each session by appending a session entry
with what changed, what was verified and what is next. Never leave a batch in
`IN_PROGRESS` without a note explaining the interruption.

## 4. Conventions

- **Money**: signed 64-bit integer minor units. No floats, ever. Inputs are
  non-negative and capped at 1,000,000,000 minor units per field.
- **Time**: store `timestamptz` in UTC. Display `Asia/Dhaka`. Exports carry UTC.
- **Identifiers**: UUIDv4 for internal keys, explicit public references
  (`C-1042`, `O-1042`, `P-1042`, `L-57`) for display. External identifiers
  match `^[A-Za-z0-9_-]{1,64}$`.
- **API**: all paths under `/v1`; internal automation routes under `/internal`.
  Errors return a stable code, a safe explanation and a trace ID.
  `401` unauthenticated, `403` prohibited, `404` out of scope, `409` stale or
  conflicting, `410` expired, `413` too large, `422` semantic validation.
- **Idempotency**: `Idempotency-Key` required on every mutating business
  command; the same key with a different request digest is `409`.
- **Concurrency**: lock the parcel row first (`SELECT FOR UPDATE`), then
  children in the order case → draft → decision → job → receipt. Never hold a
  lock across an HTTP call.
- **Workflows**: keep reference IDs and structured reason codes in n8n. Never
  pass buyer text, money values or credentials through workflow data.
- **Language**: Python type hints and Pydantic v2 models for the API; strict
  TypeScript for the desk; no `any` without a comment.
- **Naming**: `snake_case` in Python and SQL, `camelCase` in TypeScript,
  `kebab-case` for routes and file names, `SCREAMING_SNAKE_CASE` for env vars.
- **Task runner**: `node scripts/task.mjs <task>` (wrapped as `npm run <task>`).
  There is no `make`, no `bash` requirement and no PowerShell dependency.

## 5. Commands that will exist (created by batch B01 and later)

```
npm run doctor          # environment report, no secrets      AVAILABLE since B01
npm run test:b01        # B01 task-runner checks (47)          AVAILABLE since B01
npm run up              # start the sandbox stack              B02, exits 2 until then
npm run migrate         # apply Alembic migrations             B04
npm run seed            # load the fictional merchant and demo identities  B05
npm run workflows       # validate/import sanitized n8n exports B14
npm run check           # lint, typecheck, unit + contract tests B03
npm run demo            # reference walkthrough driver         B30
npm run backup          # consistent dump of both databases     B30
npm run restore-check   # restore into an isolated copy        B30
```

A task that is not implemented exits 2 and names the batch that owns it. Until a
command is implemented, do not document it as available.

## 6. Out of scope for the baseline

Live courier integration, real messages, money movement, customer data,
public hosting, paid models, multi-merchant operations, 24-hour support,
compliance certification. A change that needs any of these requires a scope
review recorded in `.parcelproof/DECISIONS.md`, per SOW §4.

## 7. Escalate instead of guessing

Stop and write a blocker when: a specification is contradictory in a way that
changes money or authority; a required dependency cannot be pinned; a
verification command fails for environmental reasons; or an action would touch
another project, expose a secret, or require a host-level install.

