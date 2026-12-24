# SESSION LOG — ParcelProof

Newest entry first. One entry per working session. Never rewrite history; add a
new entry if something was wrong.

---

## S-001 · 2026-12-24 · Phase P01 — Project initialization and readiness audit

**Operator:** principal architect / n8n engineer / ML engineer / technical lead
**Mode:** read-only audit, then documentation only
**Duration:** single session

### Inputs read completely

- `ParcelProof-PRD.md` (6 sections, 12 requirements R01–R12, 6 measures N01–N06)
- `ParcelProof-SAD.md` (6 sections, component and trust model)
- `ParcelProof-TDD.md` (12 sections, API, workflows WF01–WF06, tests T01–T18)
- `ParcelProof-SOW.md` (5 sections, D01–D05, W01–W08, M0–M4)
- Confirmed `ParcelProof-v1.0.zip` contains the same four documents under the
  older name (identical byte sizes) and `ParcelProof-Specifications.pdf` is the
  frozen PDF copy. None of these files were modified.

### Actions taken

1. Read all specifications; extracted requirements, roles, invariants, tests.
2. Audited the host: OS, Git, Node, npm, Python, pip, uv, Docker, Compose,
   WSL2, RAM, disk, listening ports, containers, images, networks, volumes.
3. Checked current official sources for every proposed dependency:
   n8n Docker documentation and v2.0/v3.0 breaking-change pages, n8n database
   support policy, n8n SSRF protection, n8n task runners, n8n execution
   settings, n8n Schedule Trigger, PostgreSQL versioning policy, Node.js
   release schedule, PyPI metadata, npm registry metadata, Docker Hub digests.
4. Wrote the project management baseline and four planning documents.
5. Initialised a local git repository on branch `main`. No remote, no push.

### Key findings

- n8n current stable is **3.7.6**, not the 1.x-era behaviour the TDD assumes.
  n8n 3.x requires Docker, renamed Activate to Publish, removed the Start node,
  deprecated internal task runners, and removed Local File/URL sources from
  Execute Sub-workflow.
- n8n supports PostgreSQL 17 and 18 only (16 for compatibility). PostgreSQL 19
  is released but not supported by n8n.
- `typescript@latest` is 7.1.2 but `typescript-eslint` peer range is `<6.1.0`,
  so TypeScript is pinned to 5.9.3.
- PostgreSQL and n8n are **not installed on the host** and will not be; both
  run in Docker. Node 24.21.0, npm 11.19.0, Python 3.14.4, pip 26.1.1, uv and
  Git 2.54.0 are present.
- Docker Desktop allocates 7.677 GiB RAM and 8 CPUs; `C:` has **17.47 GB free**
  and holds the Docker disk image — raised as critical blocker BLK-001.
- FlowForge's Supabase stack is running on 54321/54322/54324 with its own
  networks and volumes. Ports 8443, 5678 and 5432 are free. No conflict.
- No `make`, no `task`, PowerShell 5.1 only — the task runner must be Node.
- Nine specification gaps were found that need explicit decisions; three of
  them are product-visible (unmatched search, unlinked messages, job list).

### Files created

`AGENTS.md`, `README.md`, `.gitignore`, `.gitattributes`,
`.parcelproof/PROJECT_STATE.md`, `.parcelproof/DEVELOPMENT_LEDGER.md`,
`.parcelproof/DECISIONS.md`, `.parcelproof/BLOCKERS.md`,
`.parcelproof/SESSION_LOG.md`, `docs/DEVELOPMENT_PLAN.md`,
`docs/ENVIRONMENT_AUDIT.md`, `docs/ARCHITECTURE_REVIEW.md`,
`docs/REQUIREMENTS_TRACEABILITY.md`

### Decisions raised

D-001 … D-025 (see `DECISIONS.md`). Two are `Proposed` and need a later batch
to confirm: D-008 (Caddy internal CA) and D-010 (n8n SSRF allowlist).

### Blockers raised

BLK-001 (critical, disk), BLK-002 (evaluation dataset), BLK-003 (local TLS
trust), BLK-004 (second reviewer), BLK-005 (runners container). Watch list
WCH-001 … WCH-005.

### Verification

- All four documents read in full; no edits to specification files.
- Environment facts produced by live commands, not assumed.
- Version claims sourced from primary registries and vendor documentation.
- `git status` clean after the initial commit; `git log` shows one commit.

### Deliberately not done

No application code, no database, no migration, no workflow export, no model
training, no dependency installation, no container start or stop, no change to
FlowForge or any other project, no remote repository, no secrets printed.

### Next session

Start **B01 — task runner, `doctor`, repository skeleton**. Before B02, clear
BLK-001 (disk) and decide BLK-003 (TLS trust).
