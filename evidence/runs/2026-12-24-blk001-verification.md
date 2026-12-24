# BLK-001 verification — Docker storage drive and free space

- **Date:** 2026-12-24
- **Revision:** `f283af9` (B01) plus this session's documentation commit
- **Purpose:** STEP 1 of the B02 session — verify the *actual* Docker Desktop
  storage drive (not `SystemDrive` by assumption) and confirm ≥ 20 GiB free.
- **Method:** read-only. No file deleted, no Docker resource pruned, no storage
  moved, no container started, FlowForge untouched.

## 1. Where Docker Desktop actually stores data

Three independent sources agree: the data lives on **`C:`**.

| Source | Command | Observed |
|---|---|---|
| WSL registry (`HKCU:\…\Lxss`) | `Get-ItemProperty …\Lxss\*` | `docker-desktop :: \\?\C:\Users\jisan\AppData\Local\Docker\wsl\main` |
| Data VHDX on disk | `Get-ChildItem %LOCALAPPDATA%\Docker\wsl -Recurse -File` | `wsl\disk\docker_data.vhdx` **10.76 GiB** · `wsl\main\ext4.vhdx` **0.09 GiB** |
| Docker itself | `docker info --format '{{.DockerRootDir}}'` | `/var/lib/docker` (inside the VM; the VM disk is the VHDX above) |

`docker system df` (read-only) corroborates the VHDX size from inside the VM:

| Type | Total | Active | Size | Reclaimable |
|---|---|---|---|---|
| Images | 12 | 5 | 7.731 GB | 5.538 GB (71%) |
| Containers | 5 | 5 | 1.225 MB | 0 B |
| Local volumes | 3 | 1 | 177.1 MB | 0 B |
| Build cache | 0 | 0 | 0 B | 0 B |

The 5.538 GB of reclaimable images belong to the FlowForge/Supabase stack and
were **not** pruned. `%APPDATA%\Docker\settings-store.json` exposes only
`AutoStart, DisplayedOnboarding, EngineTypeWindows, InferenceCanUseGPUVariant,
LastContainerdSnapshotterEnable, LicenseTermsVersion, SettingsVersion` — no
data-folder key, so relocation is a Docker Desktop UI action, not a file edit.

## 2. Free space on the verified drive

| Drive | Used | Free | Verdict |
|---|---|---|---|
| **`C:` (verified Docker drive)** | 100.43 GiB | **17.45 GiB** | **2.55 GiB short of the 20 GiB gate** |
| `D:` | 129.74 GiB | 751.64 GiB | Candidate relocation target |
| `E:` (project files) | 22.88 GiB | 27.12 GiB | Project tree only |

`npm run doctor` agrees: `storage.drive = C:`, `freeGiB = 17.45`,
`status = warn`, `failBelowGiB = 10`, `readinessTargetGiB = 20`, exit code **0**.

## 3. Decision

**BLK-001 stays OPEN.** The gate is "≥ 20 GiB free on the Docker storage drive";
the verified figure is 17.45 GiB. Per the session instruction, B02 was **not**
started: no `infra/` directory, no Compose file, no image pulled, no container
started, no database created, no secrets generated.

The B01 failure rule (below 10 GiB) still passes, which is why `doctor` exits 0
with a warning rather than a failure. Those two thresholds remain separate
(D-026).

## 4. What the 20 GiB gate is protecting

Registry metadata for the pinned image set (compressed download, read-only query):

| Image | Tag | Compressed |
|---|---|---|
| `postgres` | 18.7 | 0.16 GiB |
| `n8nio/n8n` | 3.7.6 | 0.29 GiB |
| `n8nio/runners` | 3.7.6 | 0.18 GiB |
| `caddy` | 2.11.9-alpine | 0.02 GiB |
| `python` | 3.13-slim | 0.04 GiB |
| `node` | 24-trixie-slim | 0.08 GiB |
| **Total** | | **0.77 GiB** |

Uncompressed layers, build context, database volumes and Playwright Chromium add
to that; the 20 GiB figure is a deliberate margin for the whole sequence B02–B07,
not a measurement of one image. **B02 alone would need well under 1 GiB**, which
is why the shortfall is cheap to resolve either way.

**Image digest check (done, read-only):** `postgres:18.7` resolves to
`sha256:5bf055c7e002b432aea71501b03b09c53097f68e4456a87529efb48637fae579`, which
matches the digest pinned in `docs/ARCHITECTURE_REVIEW.md` §4.1. Nothing has
drifted since P01.

## 5. How BLK-001 can be cleared (owner: product owner)

| Option | Action | Effect |
|---|---|---|
| **A · Free space on `C:`** | Reclaim ≥ 2.55 GiB outside Docker (personal files, old downloads). **Do not** prune Docker images — that would touch FlowForge. | Doctor storage check turns `warn` → `pass`; no config change |
| **B · Move the disk image to `D:`** | Docker Desktop → Settings → Resources → Advanced → Disk image location → `D:`; then set `PARCELPROOF_DOCKER_DRIVE=D:` in `.env` | 751 GiB free; doctor measures `D:`; FlowForge data migrates with the disk |
| **C · Lower the gate** | Product owner records a decision to accept a smaller margin (e.g. 16 GiB) given the 0.77 GiB image set | Needs a new decision entry; changes a documented threshold |

Option A or B is preferred; C is a policy change and is not the agent's call.

## 6. Commands run and exit codes

| Command | Exit | Result |
|---|---|---|
| `npm run doctor` | **0** | 10 pass, 2 warn, 0 fail, 1 info |
| `npm run --silent doctor -- --json` | **0** | parses; `storage.freeGiB = 17.45`, `drive = C:` |
| `npm run --silent doctor -- --json --out evidence/runs/2026-12-24-blk001-doctor.json` | **0** | evidence written |
| `npm run test:b01` | **0** | 47 tests, 47 pass, 0 fail, 0 skipped |
| `docker system df`, `docker images`, `docker info` | 0 | read-only inventory, nothing modified |
| Docker Hub metadata queries (6 images) | — | sizes and digests only; no pull |
