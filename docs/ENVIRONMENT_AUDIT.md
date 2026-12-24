# ENVIRONMENT AUDIT — ParcelProof

**Phase:** P01 · **Date:** 2026-12-24 · **Host:** `E:\workstation\Personal Projects\ParcelProof`
**Method:** read-only inspection with host commands and registry queries. No
installation, no container start, no configuration change.

---

## 1. Host summary

| Property | Observed value |
|---|---|
| Operating system | Windows 11 Home Single Language, 10.0.26300 (build 26300), 64-bit |
| Architecture | x86_64 |
| Shell available | Windows PowerShell 5.1.26100.10248 (Desktop edition) |
| Time zone | Bangladesh Standard Time (Asia/Dhaka, UTC+06:00) |
| Logical CPUs | 8 |
| Physical memory | 15.84 GB total, 3.53 GB free at audit time |
| Disks | **2026-12-24 (post-migration):** `C:` **29.59 GiB free**, `D:` **729.94 GiB free**, `E:` 27.12 GiB free. *Original audit (2026-12-24, pre-migration):* `C:` 100.4 GB used / 17.47 GB free; `D:` 129.74 used / 751.64 free; `E:` 22.88 used / 27.12 free |
| Project location | `E:\` (NTFS) |
| WSL | WSL2, default distribution `docker-desktop`, state Running |

## 2. Software inventory

| Tool | Present | Version | Location | Required on host? | Verdict |
|---|---|---|---|---|---|
| Git | Yes | 2.54.0.windows.1 | `D:\Installed apps\Git\cmd\git.exe` | Yes — local history only | Ready |
| Node.js | Yes | v24.21.0 (Krypton LTS) | `C:\Program Files\nodejs\node.exe` | Yes — task runner and desk toolchain | Ready |
| npm | Yes | 11.19.0 | bundled with Node | Yes | Ready |
| Python | Yes | 3.14.4 | `C:\Python314\python.exe` | Optional — tooling only | Ready |
| pip | Yes | 26.1.1 | user site-packages | Optional | Ready |
| `py` launcher | Yes | 3.14 | `C:\Windows\py.exe` | No | Informational |
| `python3` alias | **No** | — | Microsoft Store stub only | No | Use `python` or `py` |
| `uv` | Yes | 0.x | `C:\Users\jisan\.local\bin\uv.exe` | Optional | Available |
| Docker Engine | Yes | 29.10.2 (Docker Desktop) | Docker Desktop bin | Yes | Ready |
| Docker Compose | Yes | v5.8.1 (plugin) | Docker CLI plugin | Yes | Ready |
| `make` | **No** | — | — | No — replaced by Node task runner | Decision D-007 |
| `task`, `pnpm`, `yarn` | **No** | — | — | No | Informational |
| `curl` | Yes | Windows built-in | — | Optional | Available |
| PostgreSQL client/server | **No** | — | — | **No — runs in Docker** | Expected |
| n8n | **No** | — | — | **No — runs in Docker** | Expected |
| Playwright (Python) | Yes | 1.60.0 | global pip | No — tests use Node Playwright | Informational |
| Global npm packages | 2 | `cloudflared@0.7.3`, `omniroute@3.8.51` | `%APPDATA%\npm` | No | Unrelated |

### Docker runtime

| Property | Value |
|---|---|
| Server version | 29.10.2, Docker Desktop, `desktop-linux` context |
| Kernel | 6.18.58.1-microsoft-standard-WSL2 |
| Storage driver | overlayfs |
| Cgroup | v2 |
| CPUs available to Docker | 8 |
| Memory available to Docker | **7.677 GiB** |
| Docker root | `/var/lib/docker` inside the WSL disk — **on `D:` since 2026-12-24** (`D:\DockerData\DockerDesktopWSL\disk\docker_data.vhdx`, 10.83 GiB; was on `C:`, D-035) |
| Images cached | 12 Supabase images only (no Postgres, n8n, Python, Node or Caddy image) |

## 3. Host vs container split

| Component | Where it runs | Why |
|---|---|---|
| React desk build | Host (Node 24) builds, container serves static output | Uses the installed Node toolchain; no runtime Node needed |
| FastAPI case service | Container `python:3.13-slim` | Reproducible interpreter, no host Python dependency |
| Local inference module | Same API image (or a sibling image on the same Python version) | Shared interpreter; no separate compute need yet |
| PostgreSQL 18.7 | Container `postgres:18.7` | Absent on host; named volume for durability |
| n8n 3.7.6 | Container `n8nio/n8n:3.7.6` | Absent on host; n8n 3.x is Docker-only |
| n8n task runner | Container `n8nio/runners:3.7.6` | n8n 3.x external runner mode (D-002) |
| TLS gateway | Container `caddy:2.11.9-alpine` | Single origin on loopback 8443 |
| Prometheus / Grafana | Optional containers, profile off | TDD §10 runs with metrics off |
| Task runner CLI | Host (Node) | Drives Compose, migrations, tests, backups |
| Playwright browsers | Host, under `node_modules`/cache | Browser tests hit the gateway on loopback |

## 4. Ports

| Port | Purpose | State | Owner |
|---|---|---|---|
| 8443 | Desk gateway (loopback) | **Free** | ParcelProof (planned) |
| 5678 | n8n editor and webhooks (loopback) | **Free** | ParcelProof (planned) |
| 5432 | PostgreSQL — not published, or loopback-only for tools | **Free** | ParcelProof (planned) |
| 5433 | Optional loopback alias for `psql` during development | Free | ParcelProof (optional) |
| 5679 | n8n task broker (internal network only) | Free | ParcelProof (internal) |
| 9090 / 3001 | Prometheus / Grafana (optional profile) | Free | ParcelProof (optional) |
| 54321 | Supabase Kong | **In use** | FlowForge — do not touch |
| 54322 | Supabase PostgreSQL | **In use** | FlowForge — do not touch |
| 54324 | Supabase Mailpit | **In use** | FlowForge — do not touch |

Other listening ports observed on the host and unrelated to this project:
135, 139, 445, 1042, 4096, 5040, 7233, 7680, 7778, 8233, 9012–9014, 12177,
13030–13032, 13508, 19206, 22112, 24830, 28252, 49664–49670, 50100, 50461,
50923, 51100, 53465–53470, 55359.

**Conclusion:** no port conflict between ParcelProof and anything currently
running. All planned ports are free.

## 5. Existing containers, networks and volumes

| Kind | Name | Status | Action |
|---|---|---|---|
| Container | `supabase_kong_FlowForge` | Up 3 h (healthy), 127.0.0.1:54321 | Do not touch |
| Container | `supabase_auth_FlowForge` | Up 3 h | Do not touch |
| Container | `supabase_rest_FlowForge` | Up 3 h | Do not touch |
| Container | `supabase_db_FlowForge` | Up 3 h (healthy), 127.0.0.1:54322 | Do not touch |
| Container | `supabase_inbucket_FlowForge` | Up 3 h (healthy), 127.0.0.1:54324 | Do not touch |
| Network | `flowforge-loopback`, `flowforge_default` | Present | Never join or remove |
| Volume | `supabase_db_FlowForge`, `supabase_storage_FlowForge`, `supabase_edge_runtime_FlowForge` | Present | Never prune |

ParcelProof will create `parcelproof_edge`, `parcelproof_internal`,
`parcelproof_pgdata`, `parcelproof_n8ndata`, `parcelproof_n8nstorage` and will
use `docker compose -p parcelproof` exclusively. No global prune command is
permitted (AGENTS.md rule 7).

## 6. Resource fit against the TDD reference host

TDD §10 suggests "four logical CPUs and 8 GiB available memory with the metrics
profile off". Observed: 8 CPUs and 7.677 GiB available to Docker.

| Dimension | Required | Available | Verdict |
|---|---|---|---|
| CPU | 4 logical | 8 | Comfortable |
| Memory | 8 GiB | 7.677 GiB | **Just under** — fits only with the metrics profile off and explicit container limits |
| Disk (images) | ~6–10 GB | **729.94 GiB on `D:`** (was 17.47 GB on `C:`) | **Comfortable** — BLK-001 resolved by D-035 on 2026-12-24 |
| Disk (project) | < 1 GB | 27.12 GB on `E:` | Fine |

Planned memory budget (must be enforced with `mem_limit` in Compose):

| Service | Limit |
|---|---|
| PostgreSQL | 1.5 GB |
| FastAPI + inference | 1.5 GB |
| n8n | 1.0 GB |
| n8n runners | 0.5 GB |
| Caddy | 0.2 GB |
| Headroom for build, browsers and WSL | remainder |

## 7. Windows-specific risks

1. **Bind-mount performance.** The project lives on `E:` (NTFS). n8n's own
   documentation warns that bind mounts across the WSL boundary are slow and
   can break permissions. *Mitigation:* named volumes for all state; code enters
   containers through images, not bind mounts.
2. **Line endings.** No `core.autocrlf` is configured globally. *Mitigation:*
   `.gitattributes` forces LF for text and CRLF only for `.ps1`/`.bat`.
3. **PowerShell 5.1.** No `&&`, no ternary, no `bash`. *Mitigation:* the task
   runner is Node (D-007); no batch or PowerShell script is required to run the
   project.
4. **Local TLS trust.** Importing a root CA into the Windows trust store needs
   an administrator prompt. *Mitigation:* BLK-003 offers two explicit options.
5. **WSL disk growth.** The Docker disk image grows and does not shrink
   automatically. *Mitigation:* a `doctor` disk check. On 2026-12-24 the image
   was moved from `C:` to `D:\DockerData` (D-035); the free-space target is now
   measured on `D:` (729.94 GiB free). `D:` is an HDD, so I/O is slower — see
   WCH-008.

## 8. Missing prerequisites

| # | Missing | Needed by | Resolution |
|---|---|---|---|
| 1 | Disk headroom on `C:` (≥ 20 GB) | B02, B07 | Product owner action — BLK-001 |
| 2 | Local TLS trust decision | B06 | Product owner action — BLK-003 |
| 3 | Second reviewer identity | T09 acceptance | Product owner action — BLK-004 |
| 4 | 120-example locked evaluation set | B16, T06, T16 | Authoring work — BLK-002 |
| 5 | Container images for n8n, runners, Postgres, Python, Node, Caddy | B02, B03, B06, B07 | Pulled by digest during those batches |
| 6 | `N8N_ENCRYPTION_KEY`, DB passwords, runner auth token | B02, B07 | Generated locally into `.env`, never committed |

Nothing on this list requires a global installation.

## 9. Environment readiness verdict

| Area | Verdict |
|---|---|
| Operating system | Ready |
| Git | Ready |
| Node.js / npm | Ready |
| Python / pip / uv | Ready (tooling only) |
| Docker / Compose / WSL2 | Ready |
| PostgreSQL | Runs in Docker — ready after pull |
| n8n | Runs in Docker — ready after pull |
| RAM | Ready within 0.32 GiB of the reference target; metrics profile stays off |
| Disk | **Not ready** — BLK-001 |
| Ports | Ready |
| Isolation from other projects | Ready — no shared resource |

**Overall:** implementation can start at **B01** immediately, because B01 needs
only Node and git. B02 onwards is gated on BLK-001 and BLK-003.

---

## 10. B01 recheck (2026-12-24)

`npm run doctor` measured the live values again. No installation, pull or
container change was made.

| Measurement | P01 audit | B01 recheck |
|---|---|---|
| Free space on `C:` (Docker drive) | 17.47 GB | **17.45 GiB** |
| Required ports 8443 / 5678 / 5432 | free | free |
| Containers visible | 5 FlowForge | 5 FlowForge, all `project flowforge` |
| Docker server / Compose | 29.10.2 / v5.8.1 | 29.10.2 / 5.8.1 |
| Total RAM / free at probe | 15.84 GB / 3.53 GB | 16221 MiB / 4745 MiB |

**Storage verdict unchanged.** 17.45 GiB passes the B01 failure rule (below
10 GiB fails) and is **2.55 GiB short** of the 20 GiB readiness target for B02
and B07. BLK-001 stays open. The doctor now measures this on every run, so the
shortfall is visible in each report rather than only in this document.

Docker Desktop's `settings-store.json` on this host exposes no data-folder key,
so the doctor attributes free space to `SystemDrive` (`C:`) unless
`PARCELPROOF_DOCKER_DRIVE` is set (D-028). If the disk image is moved to `D:`,
set that variable and re-measure.

---

## 11. Docker storage location — verified (2026-12-24)

The drive was confirmed from three independent sources rather than assumed from
`SystemDrive`. Full record: `evidence/runs/2026-12-24-blk001-verification.md`.

| Source | Observation |
|---|---|
| WSL registry `HKCU:\Software\Microsoft\Windows\CurrentVersion\Lxss` | `docker-desktop :: \\?\C:\Users\jisan\AppData\Local\Docker\wsl\main` |
| Files on disk | `%LOCALAPPDATA%\Docker\wsl\disk\docker_data.vhdx` **10.76 GiB** · `wsl\main\ext4.vhdx` **0.09 GiB** |
| `docker info` / `docker system df` | root `/var/lib/docker` inside the VM; images 7.731 GB, containers 1.2 MB, volumes 177.1 MB |

**Docker storage drive = `C:`** — confirmed, so D-028 is Accepted.

| Drive | Free | Note |
|---|---|---|
| `C:` | **17.45 GiB** | 2.55 GiB short of the 20 GiB readiness gate (BLK-001 open) |
| `D:` | 751.64 GiB | relocation candidate |
| `E:` | 27.12 GiB | project files only |

Pinned image set, compressed download from registry metadata: postgres 18.7
0.16 GiB · n8n 3.7.6 0.29 GiB · runners 3.7.6 0.18 GiB · caddy 0.02 GiB ·
python 3.13-slim 0.04 GiB · node 24-trixie-slim 0.08 GiB — **0.77 GiB total**.
`postgres:18.7` still resolves to `sha256:5bf055c7…`, matching the P01 pin.

`settings-store.json` exposes only `AutoStart, DisplayedOnboarding,
EngineTypeWindows, InferenceCanUseGPUVariant, LastContainerdSnapshotterEnable,
LicenseTermsVersion, SettingsVersion` — no data-folder key, so relocation is a
Docker Desktop UI action, not a file edit.

### After B02

| Measurement | Value |
|---|---|
| Free on `C:` after pulling `postgres:18.7` and starting the stack | **18.73 GiB** |
| Image pulled | `postgres:18.7` by digest, 676 MB local (no tag) |
| Volume | `parcelproof_pgdata` → `/var/lib/postgresql` (D-034) |
| Network | `parcelproof_internal` (`internal: true`); `parcelproof_edge` declared, created at B06 |
| Storage delta for B02 | 18.77 → 18.73 GiB (0.04 GiB) |

Still above the 15 GiB B02 floor; below the 20 GiB B07 requirement (WCH-006).


