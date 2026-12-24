# BLOCKERS — ParcelProof

A blocker is anything that stops a batch from reaching `PASS`. Each entry names
the batch it stops, the owner who can clear it, and the exact unblock
condition. Clear a blocker only with evidence; then move it to the
"Resolved" table.

## Open

| ID | Severity | Blocks | Blocker | Owner | Unblock condition |
|---|---|---|---|---|---|
| BLK-002 | High | B16, B17 | The 120-example locked evaluation set (30 per writing style, 6 per class per style) does not exist. TDD §8.3 requires independently written examples; it is authoring work, not code. | Developer | A dataset manifest with 120 labelled examples across Bangla, Banglish, English and mixed styles, held apart from training material. |
| BLK-003 | Medium | B06 | No `mkcert` on the host and no trusted local CA. SAD §2 requires "a trusted local certificate" on loopback port 8443. | Product owner | Decide between (a) Caddy internal CA with the root certificate imported into the Windows trust store (needs an administrator prompt), or (b) a self-signed certificate plus an accepted browser warning documented as a limitation. |
| BLK-004 | Medium | B21, T09 | Independent review needs a second person (SOW §3). One person switching accounts verifies software controls only. | Product owner | Name a second reviewer, or record the limitation in the handover package and mark T09 as "controls verified by role switch, independence not verified". |
| BLK-005 | Medium | B07 | n8n 3.0 deprecated internal task runners and 3.x expects an external `n8nio/runners` container. The SAD/TDD container list does not mention it. | Architect | Accept decision D-002 (add the runners container) before B07 starts, and reflect it in the Compose topology. |

## Watch list (not yet blocking)

| ID | Risk | Trigger that makes it a blocker |
|---|---|---|
| WCH-001 | Host free RAM was 3.53 GB of 15.84 GB with FlowForge running; Docker Desktop is capped at 7.677 GiB. | Any container is OOM-killed during `up`, or the correction-latency workload (T15) misses because of memory pressure. |
| WCH-002 | Bind mounts from `E:` (NTFS) into Linux containers are slow and can break file permissions; n8n documents this explicitly for Windows. | Any service needs live source bind-mounting. Mitigation: named volumes for state, images for code. |
| WCH-003 | n8n 3.x does not save execution data when `EXECUTIONS_DATA_SAVE_ON_ERROR=none`, while TDD §6 requires a real triggered failure check for WF06. | WF06 receives an incomplete payload. Mitigation: confirm in B23 and rely on the `incidents` table as the record. |
| WCH-004 | `C:` disk also holds the WSL virtual disk, which grows and does not shrink automatically. | Free space on `C:` drops below 5 GB at any point. |
| WCH-005 | Host Python is 3.14.4; the API image will pin 3.13. Divergent interpreters can hide bugs in host-run tooling. | Any host-run Python task behaves differently from the container. Mitigation: run all Python through the container. |
| WCH-007 | **Mid-batch floor.** D-030 stops infrastructure expansion if free space falls below **15 GiB**. Since the migration `D:` holds 729.9 GiB, so the floor is far away. | `npm run doctor` reports `storage.freeGiB` below 15 at any point. `up` refuses to start below this floor. |
| WCH-008 | **Docker data now sits on an HDD.** `D:` is a SATA HDD (ST1000LM035); `C:` was NVMe. | Container/volume I/O becomes a bottleneck in T15 performance work (B27). Measure before concluding; the migration was a deliberate trade. |
| WCH-009 | **FlowForge was found stopped** at the end of the B04 session (`FinishedAt 2026-12-24T15:24:16Z`, exit 0, `restart=unless-stopped`; `compose ls` showed `flowforge exited(5)`). Cause not attributable from ParcelProof; not restarted, because FlowForge is out of bounds. | Any ParcelProof command needs FlowForge to be running (none does today), or a future session finds it stopped again with a different timestamp. |

## Resolved

| ID | Resolution | Date | Evidence |
|---|---|---|---|
| BLK-001 | **Fully resolved.** Docker Desktop storage migrated from `C:` to `D:\DockerData` (D-035). The active disk is `D:\DockerData\DockerDesktopWSL\disk\docker_data.vhdx`, confirmed by file, WSL registry and `CustomWslDistroDir`. `D:` has **729.93 GiB free** — the **20 GiB** readiness target (and the B07 gate) passes. `C:` reclaimed 10.90 GiB. `PARCELPROOF_DOCKER_DRIVE=D:` is set in `.env`. | 2026-12-24 | `evidence/runs/2026-12-24-docker-migration-evidence.md`; `evidence/runs/2026-12-24-docker-migration-doctor.json` |
