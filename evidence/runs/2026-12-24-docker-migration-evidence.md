# Docker Desktop storage migration — C: → D:\DockerData

- **Date:** 2026-12-24
- **Scope:** infrastructure maintenance (Docker Desktop 4.103.0, WSL2 backend)
- **Result:** **PASS**
- **Authorised:** yes — migration, backup, verification and ParcelProof configuration
- **Backup retained:** `D:\DockerBackup\20261224-191441` (not deleted)

## 1. Migration mechanism

Docker Desktop CLI 4.103 exposes no disk-location command, so the supported GUI
path was used by the operator: **Settings → Resources → Advanced → Disk image
location → `D:\DockerData` → Apply & restart**. No registry edit, no junction,
no symlink, no WSL unregister, no manual VHDX move.

## 2. Where the disk is now (three independent confirmations)

| Source | Observation |
|---|---|
| File on disk | `D:\DockerData\DockerDesktopWSL\disk\docker_data.vhdx` — **10.832 GiB** |
| WSL registry `BasePath` | `docker-desktop :: \\?\D:\DockerData\DockerDesktopWSL\main` |
| Docker Desktop setting | `%APPDATA%\Docker\settings-store.json` → `CustomWslDistroDir = D:\DockerData\DockerDesktopWSL` |

`D:\DockerData\DockerDesktopWSL\main\ext4.vhdx` (0.094 GiB) moved with it.

**Old location is inactive:** `C:\Users\jisan\AppData\Local\Docker\wsl` contains
**0 files** (only an empty `disk` folder); `docker_data.vhdx` on `C:` does not exist.
It was removed by Docker Desktop itself — not by this session.

## 3. Storage before and after

| Point | `C:` free | `D:` free |
|---|---|---|
| Phase 1 (before backup) | 18.72 GiB | 751.64 GiB |
| After offline backup (10.787 GiB copy) | 18.69 GiB | 740.86 GiB |
| **After migration** | **29.59 GiB** | **729.94 GiB** |

**Reclaimed on `C:`: +10.90 GiB** (18.69 → 29.59). `D:` absorbed 10.92 GiB for
the migrated image.

## 4. Inventory comparison (before vs after)

| Kind | Before | After | Diff |
|---|---|---|---|
| Containers | 6 (all running) | 6 (all running, same images) | none |
| Images | 13 | 13 | none |
| Networks | 6 | 6 | none |
| Volumes | 4 | 4 | none |

`Compare-Object` returned no differences for images, networks or volumes.
All six containers kept `restart=unless-stopped` and returned automatically.

## 5. Data integrity

| Check | Result |
|---|---|
| FlowForge Supabase — user tables across schemas | **102** (unchanged) |
| FlowForge Supabase — live rows | **24** (unchanged) |
| FlowForge Supabase — databases | 5 |
| FlowForge volume `supabase_db_FlowForge` | present, original creation date 2026-12-17 preserved |
| ParcelProof — databases | `parcelproof`, `n8n` |
| ParcelProof — identities | 5, none privileged |
| ParcelProof — schema `app` owner | `parcelproof_owner` |
| ParcelProof — migrator membership | `inherit_option = false` |

## 6. Persistence across a second Docker Desktop restart

A marker table `app.migration_probe` was created with one row, then Docker
Desktop was stopped and started again.

| Check after restart | Result |
|---|---|
| Containers | all 6 running, 4 healthy (the other 2 have no healthcheck) |
| Marker row | **survived** (`note=pre-restart-marker`) |
| FlowForge tables / rows | 102 / 24 — unchanged |
| Data disk | still `D:\DockerData\DockerDesktopWSL\disk\docker_data.vhdx`; no copy on `C:` |

The marker table was dropped afterwards; schema `app` is empty again.

## 7. ParcelProof configuration

| Item | Value |
|---|---|
| `.env` | `PARCELPROOF_DOCKER_DRIVE=D:` added (git-ignored, verified by `git check-ignore`) |
| `.env.example` | key documented with a comment, so `init-env` regenerates it |
| Doctor change | `probe.mjs` now merges `.env` under the process environment so the drive override is honoured (process env wins) |
| `up` change | uses the same merged environment for its storage floor |
| Regression test | `tests/b02/docker-drive.test.mjs` — 5 checks |

## 8. Verification commands

| Command | Exit | Result |
|---|---|---|
| `npm run doctor` | **0** | 12 pass, 0 warn, 0 fail · `D:` 729.93 GiB · status **pass** |
| `npm run --silent doctor -- --db` | **0** | 16 pass, 0 warn, 0 fail, 1 info |
| `npm run --silent doctor -- --json` | **0** | `storage.drive=D:`, `readiness`: B02 **preferred**, B07 **preferred** |
| `npm run test:b01` | **0** | 45/45 |
| `npm run test:b02` | **0** | 54/54 (49 + 5 new drive checks) |
| `npm run --silent up -- --dry-run` | **0** | reports `drive: D:`, 729.93 GiB |

## 9. Remaining Docker-related storage on `C:`

| Path | Size | Disposition |
|---|---|---|
| `%LOCALAPPDATA%\Programs\DockerDesktop` | 3,344 MB | Docker Desktop **application** — stays on `C:` by policy |
| `%USERPROFILE%\.docker\cli-plugins` | 702 MB | CLI plugins (application tooling, not data) — not relocated |
| `%LOCALAPPDATA%\Docker` | 22 MB | logs; `wsl\disk` is an empty folder (0 bytes) |
| `%APPDATA%\Docker` | 0.7 MB | settings |

**No Docker data (images, containers, volumes, build cache) remains on `C:`.**

## 10. Notes and limitations

1. `D:` is a **SATA HDD** (Seagate ST1000LM035, disk 0); `C:` is an **NVMe SSD**
   (TwinMOS, disk 1). Container and volume I/O is therefore slower after the
   move. Accepted by the operator as a deliberate trade for reclaiming `C:`.
2. Running two `doctor` processes **concurrently** can produce a false
   "port in use" failure: the availability probe binds each port for a moment,
   so the second process sees the first one's bind. Observed once during this
   session and confirmed by a sequential re-run. Not a defect in normal use.
3. The empty `%LOCALAPPDATA%\Docker\wsl\disk` folder was left in place; it holds
   no data and Docker Desktop reuses it if the location is ever set back.
4. The backup in `D:\DockerBackup\20261224-191441` is retained in full; nothing
   was deleted.
