# DATA MODEL — ParcelProof

**Batch:** B05 · **Revision:** `9a1c4f7b2d30` · **Schema:** `app` · **Database:** `parcelproof`

This document describes the schema that exists after B05. The migrations
(`services/api/alembic/versions/`) are the authoritative definition; this file
explains *why* it is shaped that way and how to operate it. Business rules that
belong to later batches are named as such and are **not** implemented here.

B04 created 28 tables in `bcf44cc3e960`. B05 added no table: it extended
`source_credentials` with the service-scope columns (`9a1c4f7b2d30`) because the
row already carried the merchant, source, courier, secret digest and revocation
that machine authentication needs (D-045).

---

## 1. Shape of the model

Three ideas explain almost every constraint:

1. **Merchant scope is structural.** Every business row carries `merchant_id`,
   and each child references its parent through the compound key
   `(merchant_id, id)`. A row therefore cannot point at another merchant's
   object — the database refuses it, not the application (TDD section 3).
2. **Evidence is append-only; heads move.** `source_events` are immutable facts.
   `evidence_heads` is the single mutable pointer naming the current version for
   one *slot*. Versions compare only inside a slot (D-014), so a delivery can
   never supersede a payout.
3. **State machines are columns with a vocabulary.** Enumerations are `text` plus
   a `CHECK`, not PostgreSQL `ENUM` types, so adding a value later is a normal
   migration rather than a type rewrite (D-041).

Money is `bigint` minor units, never numeric or float (D-013), and every money
column carries `>= 0 AND <= 1,000,000,000`. Differences may be negative and are
bounded symmetrically. Time is `timestamptz`, always UTC.

---

## 2. Entity diagram

```mermaid
erDiagram
    merchants ||--o{ memberships : "role per member"
    users ||--o{ memberships : holds
    users ||--o{ sessions : opens
    merchants ||--o{ sources : owns
    merchants ||--o{ parcels : owns
    couriers ||--o{ parcels : carries
    sources ||--o{ source_credentials : "bound to one courier"
    couriers ||--o{ source_credentials : attributes
    sources ||--o{ imports : receives
    imports ||--o{ import_rows : stages
    parcels ||--o{ source_events : "facts about"
    sources ||--o{ source_events : emits
    source_events ||--o{ evidence_heads : accepted
    parcels ||--o{ evidence_heads : "current per slot"
    parcels ||--o{ conflicts : "open per slot"
    merchants ||--o{ agreements : "fee policy"
    couriers ||--o{ agreements : "fee policy"
    parcels ||--|| cases : "one case"
    cases ||--o{ calculations : "one per revision"
    cases ||--o{ drafts : "one pending"
    drafts ||--|| decisions : "one terminal"
    drafts ||--o{ actions : schedules
    actions ||--|| receipts : "one receipt"
    cases ||--o{ messages : linked
    messages ||--o{ predictions : scored
    merchants ||--o{ jobs : queues
    merchants ||--o{ commands : idempotency
    merchants ||--o{ audit : "append-only"
    merchants ||--o{ incidents : logs
    merchants ||--o{ retention_runs : purges
```

---

## 3. Tables

### Identity and access

| Table | Purpose | Key constraints |
|---|---|---|
| `merchants` | Root of every scope | `merchant_ref` unique, `^[A-Za-z0-9_-]{1,64}$`; currency `BDT`; environment `sandbox`/`test` |
| `users` | Desk people | `username` unique; `password_hash` filled by B05 |
| `memberships` | Role per member | role in analyst/reviewer/lead/maintainer; unique (merchant, user, role); **one active role per member** |
| `sessions` | Opaque sessions | `token_hash` unique; `idle_expires_at <= absolute_expires_at`; `absolute_expires_at > issued_at` |

### Sources and parcels

| Table | Purpose | Key constraints |
|---|---|---|
| `couriers` | Carriers (global) | `courier_ref` unique |
| `sources` | A merchant's feeds | unique (merchant, kind, name); `(merchant_id, id)` unique for scoped links |
| `source_credentials` | Authenticates a machine caller (D-015, D-045) | compound FK to `sources`; unique (merchant, label); `kind` = source/automation; **non-empty `allowed_operations`**; a source credential must name its courier; no human-only operation may appear |
| `parcels` | The row that is locked | **unique (merchant, courier, parcel_ref)**; `(merchant_id, id)` unique |
| `imports` | One uploaded file | status vocabulary; `completed_at` set exactly when terminal |
| `import_rows` | Staged line | unique (import, row_number); accepted rows must link an event; invalid/conflicting rows must carry a code; `parcel_ref` staged early for the pause rule (M-15) |

### Evidence

| Table | Purpose | Key constraints |
|---|---|---|
| `source_events` | Immutable facts | unique (merchant, source, external_id); version >= 1; `slot_line_ref` only for payouts; per-kind fact shape; money bounds; partial-approval flag only on partial deliveries |
| `evidence_heads` | Current accepted version per slot | one head per slot, via two partial unique indexes because NULLs differ |
| `conflicts` | Disputed slots | one **open** conflict per slot; a resolved conflict must name resolver, time, note and superseding event |
| `agreements` | Courier fee policy | unique (merchant, courier, version); `effective_start < effective_end`; fee bounded; **EXCLUDE** prevents overlapping windows |

### Case work

| Table | Purpose | Key constraints |
|---|---|---|
| `cases` | One per parcel | `public_ref` unique; state vocabulary; revision >= 1; unique (merchant, parcel); `first_divergence_at` (M-07) |
| `calculations` | Result per revision | unique (case, revision); MATCHED requires zero delta; money bounded; append-only for the runtime role |
| `messages` | Inbound buyer text | unique (merchant, source, external_id); purge clears text but keeps the row |
| `predictions` | Label per message/model | score in basis points 0-10000; manual labels name a reviewer |
| `model_registry` | Inference artefacts | `model_id` unique; **at most one active** |
| `drafts` | Frozen inquiry text | **one pending draft per case**; body non-blank; 24-hour expiry recorded |
| `decisions` | Terminal review | **one decision per draft**; reason required |
| `actions` | Scheduled inquiry | **one live action per (case, revision, kind)** |
| `receipts` | Proof of delivery | **one per action** and **one per (case, revision, kind)**; append-only |

### Operations

| Table | Purpose | Key constraints |
|---|---|---|
| `jobs` | The queue | unique (merchant, job_key); `attempt <= max_attempts`; a leased job must carry a token and expiry and only a leased job may; partial indexes for pending due time and lease expiry |
| `commands` | Idempotency | unique (merchant, actor_kind, actor_id, operation, idempotency_key); `completed_at` matches status |
| `audit` | Ordered history | identity primary key; append-only for the runtime role |
| `incidents` | Sanitized failures | severity vocabulary; open-incident index |
| `retention_runs` | Purge bookkeeping | a terminal run records when it finished |

---

## 4. Enforced by the database versus deferred

Everything in the left column is a constraint or grant, verified by
`tests/test_schema_invariants.py` and `tests/test_db_permissions.py`. The right
column is application logic owned by a later batch — do not assume it exists.

| Enforced here | Deferred, with the batch that owns it |
|---|---|
| Merchant scoping on every child row | Version comparison, duplicate/historical/conflict classification and head movement — **B10** (TDD section 4) |
| Parcel, source-event and case identities | Draft expiry, reviewer != author, revision matching — **B20/B21** |
| One case per parcel | Job claiming (`SKIP LOCKED`), lease renewal, retry backoff, quarantine — **B22/B23** |
| One pending draft; one decision per draft | Retention selection and per-table `DELETE` grants — **B24** |
| One live action; receipt uniqueness | Fee selection, expected/delta arithmetic, reason codes — **B12/B13** |
| Idempotency key uniqueness; job lease shape | Session lifetime enforcement, CSRF, role matrix — **B05** |
| Money bounds and per-kind fact shape | |
| One head per slot; one open conflict per slot | |
| Non-overlapping agreements; single active model | |
| Audit ordering; append-only privileges | |

---

## 5. Roles and privileges

Five identities, none a superuser (D-012). The migration re-asserts the matrix so
a clean install is configured exactly like the original database.

| Object | `parcelproof_owner` | `parcelproof_migrator` | `parcelproof_app` | `parcelproof_maint` | `n8n_owner` |
|---|---|---|---|---|---|
| Schema `app` | owner, DDL | via `SET ROLE` | `USAGE` | `USAGE` | none |
| Mutable tables | all | all (as owner) | `SELECT, INSERT, UPDATE` | `SELECT` | none |
| `audit`, `source_events`, `receipts`, `calculations`, `decisions` | all | all | `SELECT, INSERT` only | `SELECT` | none |
| `DELETE` on any table | yes | yes | **never** | not yet (B24 grants per table) | none |
| `ALTER` / ownership change | yes | no | **no** | no | no |
| `app.alembic_version` | owner | read/write | `SELECT` | `SELECT` | none |
| Database `parcelproof` | owner | `CONNECT` | `CONNECT` | `CONNECT` | **no CONNECT** |
| Database `n8n` | — | — | — | — | owner |

The runtime identity is not a member of the owner, so `SET ROLE` is not available
to it; the migrator is a member **with `INHERIT FALSE`**, so it must ask
explicitly and cannot create objects it would own itself.

---

## 6. Migrations

```powershell
npm run migrate                # upgrade to head; records the revision in .env
npm run migrate -- --check     # report code head, applied revision, expectation
npm run migrate -- --db <name> # target another database (clean-install tests)
npm run migrate -- --no-expect # do not touch .env
```

* Everything runs in a throwaway container from the `api-migrate` service
  (profile `tools`), as `parcelproof_migrator`. No request-serving container ever
  holds the migration identity.
* `alembic.ini` contains no URL; `alembic/env.py` builds it from the same
  validated settings the application uses.
* Revisions live in `services/api/alembic/versions/` and are linted by
  `npm run check` like any other code.
* Downgrade for a rollback rehearsal: `docker compose … run --rm api-migrate
  python -m alembic downgrade base` — **sandbox databases only**.

### Revision policy (D-039)

`app.alembic_version` lives in the `app` schema so the runtime identity can read
it. `PARCELPROOF_EXPECTED_SCHEMA_REVISION` in `.env` names the revision the code
expects:

| Applied revision | Expectation | `/health/ready` |
|---|---|---|
| equals the head | equals the applied revision | `200`, `schema.status = ok` |
| older or absent | set | `503`, `SCHEMA_REVISION_MISMATCH` |
| any | empty | `200`, `schema.status = not_enforced` |

`npm run migrate` writes the new head into `.env` after a successful upgrade, so
the expectation cannot drift from the shipped code by hand.

---

## 7. Recovery procedure

1. **A migration fails mid-way.** Alembic runs each revision in one transaction on
   PostgreSQL, so a failure leaves the previous revision applied. Read the error,
   fix the revision, and re-run `npm run migrate`. Never edit `alembic_version`
   by hand.
2. **The expectation is wrong after a rollback.** Run `npm run migrate -- --check`
   to compare head, applied and expected, then `npm run migrate` to converge, or
   set `PARCELPROOF_EXPECTED_SCHEMA_REVISION` to the revision you actually
   deployed.
3. **A clean install did nothing.** Check that `alembic/env.py` still commits the
   `CREATE SCHEMA` bootstrap before configuring the context; without that commit
   the schema is created inside a discarded transaction (recorded as D-044).
4. **A table is missing on a fresh database.** Confirm the database was created by
   this project's migration rather than hand-made: the only supported path is
   `npm run migrate -- --db <name>`.
5. **Restore.** B30 owns backup and restore. Until then, the safest recovery is a
   fresh database plus `npm run migrate`, because no business data is seeded
   before B05.


