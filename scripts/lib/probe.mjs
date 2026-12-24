// Read-only host probes for the doctor task.
// No writes, no installs, no image pulls, no container start or stop.

import fs from 'node:fs';
import net from 'node:net';
import os from 'node:os';
import path from 'node:path';
import { captureOutput, decodeOutput, firstLine, npmVersion, resolveCommand } from './commands.mjs';
import { collectSecretPresence, collectSecretValues, readEnvFile } from './env-file.mjs';

/** Ports the sandbox needs. Order is part of the report contract. */
export const PORTS = [
  { port: 8443, purpose: 'desk gateway (loopback)' },
  { port: 5678, purpose: 'n8n editor (loopback)' },
  { port: 5432, purpose: 'PostgreSQL' },
];

/** B01 fails below this; the B02/B07 readiness target is separate. */
export const FAIL_BELOW_GIB = 10;
export const READINESS_TARGET_GIB = 20;

const DOCKER_TIMEOUT_MS = 8000;

function round2(value) {
  return Math.round(value * 100) / 100;
}

export function probeHost() {
  const totalBytes = os.totalmem();
  const freeBytes = os.freemem();
  return {
    platform: os.platform(),
    release: os.release(),
    arch: os.arch(),
    osName: os.version(),
    osVersion: os.release(),
    timezone: Intl.DateTimeFormat().resolvedOptions().timeZone ?? null,
    cpus: os.cpus().length,
    totalMemoryMiB: Math.round(totalBytes / 1024 / 1024),
    freeMemoryMiB: Math.round(freeBytes / 1024 / 1024),
  };
}

/**
 * The Docker Desktop disk image lives on the Windows system drive by default.
 * Docker Desktop 4.103 keeps the chosen location in
 * `%APPDATA%\Docker\settings-store.json` as `CustomWslDistroDir`; the doctor
 * reads PARCELPROOF_DOCKER_DRIVE (from .env or the environment) and otherwise
 * falls back to SystemDrive. Re-measure whenever the location changes.
 */
export function resolveDockerDrive(env = process.env, platform = process.platform) {
  if (platform !== 'win32') return '/';
  const override = env.PARCELPROOF_DOCKER_DRIVE;
  if (typeof override === 'string' && /^[A-Za-z]:$/.test(override.trim())) return override.trim().toUpperCase();
  const systemDrive = env.SystemDrive;
  if (typeof systemDrive === 'string' && /^[A-Za-z]:$/.test(systemDrive.trim())) return systemDrive.trim().toUpperCase();
  return 'C:';
}

/**
 * Merge a parsed .env map under the process environment: a value in the
 * process environment wins when both define the same key.
 */
export function effectiveEnv(envFile, env = process.env) {
  return { ...(envFile ? Object.fromEntries(envFile) : {}), ...env };
}

export function probeStorage(drive) {
  const target = process.platform === 'win32' ? `${drive}\\` : '/';
  try {
    const stats = fs.statfsSync(target);
    const freeBytes = Number(stats.bavail) * Number(stats.bsize);
    return { drive, freeGiB: round2(freeBytes / 1024 ** 3), probed: true, error: null };
  } catch (error) {
    return { drive, freeGiB: null, probed: false, error: error.code ?? 'ERROR' };
  }
}

/** Momentary loopback bind, released immediately; no listener persists. */
export function probePort(port, host = '127.0.0.1') {
  return new Promise((resolve) => {
    const server = net.createServer();
    let settled = false;
    const finish = (available, code) => {
      if (settled) return;
      settled = true;
      try {
        server.close();
      } catch {
        // already closed
      }
      resolve({ available, code });
    };
    server.unref();
    server.once('error', (error) => finish(false, error.code ?? 'ERROR'));
    server.listen({ port, host, exclusive: true }, () => finish(true, null));
  });
}

export async function probePorts() {
  const results = [];
  for (const entry of PORTS) {
    const { available } = await probePort(entry.port);
    results.push({ port: entry.port, purpose: entry.purpose, available });
  }
  return results;
}

function parseComposeProject(labels) {
  if (typeof labels !== 'string') return null;
  for (const part of labels.split(',')) {
    const [key, ...rest] = part.split('=');
    if (key === 'com.docker.compose.project') return rest.join('=') || null;
  }
  return null;
}

export function probeDocker({ env = process.env, platform = process.platform } = {}) {
  const dockerPath = resolveCommand('docker', { env, platform });
  if (!dockerPath) {
    return {
      present: false,
      daemonReachable: false,
      serverVersion: null,
      containers: [],
      foreignCount: 0,
      error: 'docker not found on PATH',
    };
  }

  const info = captureOutput(dockerPath, ['info', '--format', '{{.ServerVersion}}'], {
    timeoutMs: DOCKER_TIMEOUT_MS,
    env,
  });
  if (!info.ok) {
    return {
      present: true,
      daemonReachable: false,
      serverVersion: null,
      containers: [],
      foreignCount: 0,
      error: `docker info failed (${info.error})`,
    };
  }
  const serverVersion = firstLine(decodeOutput(info.stdout));

  const ps = captureOutput(dockerPath, ['ps', '-a', '--format', '{{json .}}'], {
    timeoutMs: DOCKER_TIMEOUT_MS,
    env,
  });
  const containers = [];
  if (ps.ok) {
    for (const line of decodeOutput(ps.stdout).split(/\r?\n/)) {
      const trimmed = line.trim();
      if (!trimmed.startsWith('{')) continue;
      try {
        const row = JSON.parse(trimmed);
        containers.push({
          name: row.Names ?? row.Name ?? 'unknown',
          image: row.Image ?? 'unknown',
          state: row.State ?? 'unknown',
          project: parseComposeProject(row.Labels),
        });
      } catch {
        // ignore malformed rows
      }
    }
  }
  containers.sort((a, b) => String(a.name).localeCompare(String(b.name)));

  return {
    present: true,
    daemonReachable: true,
    serverVersion,
    containers,
    foreignCount: containers.filter((container) => container.project !== 'parcelproof').length,
    error: null,
  };
}

export function probeWsl({ env = process.env, platform = process.platform } = {}) {
  if (platform !== 'win32') return { present: false, distro: null };
  const wslPath = resolveCommand('wsl', { env, platform });
  if (!wslPath) return { present: false, distro: null };
  const result = captureOutput(wslPath, ['-l', '-q'], { timeoutMs: DOCKER_TIMEOUT_MS, env });
  if (!result.ok) return { present: true, distro: null };
  return { present: true, distro: firstLine(decodeOutput(result.stdout)) };
}

export function probeTools({ env = process.env, platform = process.platform, dockerState } = {}) {
  const tools = [];

  tools.push({
    name: 'node',
    required: true,
    present: true,
    version: process.version.replace(/^v/, ''),
    note: null,
  });

  const npm = npmVersion({ env, platform });
  tools.push({ name: 'npm', required: false, present: Boolean(npm), version: npm, note: null });

  const gitPath = resolveCommand('git', { env, platform });
  let gitVersion = null;
  if (gitPath) {
    const git = captureOutput(gitPath, ['--version'], { env });
    const match = git.ok ? /git version (\S+)/.exec(decodeOutput(git.stdout)) : null;
    gitVersion = match ? match[1] : null;
  }
  tools.push({ name: 'git', required: true, present: Boolean(gitPath), version: gitVersion, note: null });

  const docker = dockerState ?? probeDocker({ env, platform });
  tools.push({
    name: 'docker',
    required: true,
    present: docker.present,
    version: docker.serverVersion,
    note: docker.present && !docker.daemonReachable ? docker.error : null,
  });

  let composeVersion = null;
  let composeNote = null;
  const dockerPath = resolveCommand('docker', { env, platform });
  if (dockerPath) {
    const compose = captureOutput(dockerPath, ['compose', 'version'], { timeoutMs: DOCKER_TIMEOUT_MS, env });
    if (compose.ok) {
      const match = /(\d+\.\d+\.\d+)/.exec(decodeOutput(compose.stdout));
      composeVersion = match ? match[1] : firstLine(decodeOutput(compose.stdout));
    } else {
      composeNote = 'docker compose plugin unavailable';
    }
  }
  tools.push({
    name: 'docker compose',
    required: true,
    present: Boolean(dockerPath) && composeVersion !== null,
    version: composeVersion,
    note: composeNote,
  });

  const wsl = probeWsl({ env, platform });
  tools.push({
    name: 'wsl',
    required: false,
    present: wsl.present,
    version: null,
    note: wsl.present ? `distro ${wsl.distro ?? 'unknown'}` : null,
  });

  return tools;
}

/** Collect the full snapshot plus the secret values needed to scrub output. */
export async function collectSnapshot({
  repoRoot,
  now = new Date(),
  env = process.env,
  platform = process.platform,
} = {}) {
  const envFile = readEnvFile(path.join(repoRoot, '.env'));
  // .env supplies local overrides such as PARCELPROOF_DOCKER_DRIVE; the process
  // environment wins when both define the same key.
  const merged = effectiveEnv(envFile, env);

  const host = probeHost();
  const docker = probeDocker({ env: merged, platform });
  const tools = probeTools({ env: merged, platform, dockerState: docker });
  const ports = await probePorts();
  const storage = probeStorage(resolveDockerDrive(merged, platform));
  const wsl = probeWsl({ env: merged, platform });

  const secrets = collectSecretPresence({ envFile, processEnv: env });
  const secretValues = collectSecretValues({ envFile, processEnv: env });

  const snapshot = {
    generatedAt: now.toISOString(),
    host,
    tools,
    ports,
    storage: {
      ...storage,
      failBelowGiB: FAIL_BELOW_GIB,
      readinessTargetGiB: READINESS_TARGET_GIB,
    },
    docker,
    wsl,
    env: { filePresent: envFile !== null, secrets },
  };

  return { snapshot, secretValues };
}

