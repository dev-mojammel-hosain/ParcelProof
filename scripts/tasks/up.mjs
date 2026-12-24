// `up` — start the ParcelProof sandbox stack, scoped to the parcelproof project.
//
// Guards, in order:
//   1. the compose project must resolve to `parcelproof`
//   2. the env file must exist and hold real (non-placeholder) secrets
//   3. free space on the verified Docker drive must meet the current stage floor
//
// Exit codes: 0 started (or dry-run printed), 1 a check failed, 2 usage/guard error.

import { spawnSync } from 'node:child_process';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { COMPOSE_PROJECT, composeArgs, resolveProjectName } from '../lib/compose.mjs';
import { SENSITIVE_KEYS, isPlaceholderValue, readEnvFile } from '../lib/env-file.mjs';
import { probeStorage, resolveDockerDrive, effectiveEnv } from '../lib/probe.mjs';
import { CURRENT_STAGE, currentStageMinimumGiB } from '../lib/storage-policy.mjs';

const HERE = path.dirname(fileURLToPath(import.meta.url));
const REPO_ROOT = path.resolve(HERE, '..', '..');
const COMPOSE_PATH = path.join(REPO_ROOT, 'infra', 'compose', 'compose.yaml');

export const USAGE = 'Usage: node scripts/task.mjs up [--dry-run] [--env-path <path>]';

function sleepSync(ms) {
  Atomics.wait(new Int32Array(new SharedArrayBuffer(4)), 0, 0, ms);
}

function parseRows(stdout) {
  const text = String(stdout).trim();
  if (text === '') return [];
  try {
    const parsed = JSON.parse(text);
    return Array.isArray(parsed) ? parsed : [parsed];
  } catch {
    return text
      .split(/\r?\n/)
      .map((line) => line.trim())
      .filter((line) => line.startsWith('{'))
      .map((line) => {
        try {
          return JSON.parse(line);
        } catch {
          return null;
        }
      })
      .filter(Boolean);
  }
}

function waitForHealthy(compose, timeoutMs = 120000) {
  const deadline = Date.now() + timeoutMs;
  let last = null;
  while (Date.now() < deadline) {
    const result = spawnSync('docker', [...compose, 'ps', '--format', 'json'], {
      encoding: 'utf8',
      timeout: 15000,
    });
    if (result.status === 0) {
      const rows = parseRows(result.stdout);
      last = rows.find((row) => row.Service === 'db' || String(row.Name ?? '').includes('parcelproof-db')) ?? null;
      if (last && last.Health === 'healthy') return { ok: true, row: last };
    }
    sleepSync(2000);
  }
  return { ok: false, row: last };
}

export async function run(argv = []) {
  let dryRun = false;
  let envFile = path.join(REPO_ROOT, '.env');

  for (let index = 0; index < argv.length; index += 1) {
    const arg = argv[index];
    if (arg === '--dry-run') {
      dryRun = true;
    } else if (arg === '--env-path') {
      // Deliberately not `--env-file`: Node consumes that flag itself anywhere
      // in argv, so it can never reach this task.
      const next = argv[index + 1];
      if (!next || next.startsWith('--')) {
        process.stderr.write('--env-path requires a path\n');
        process.stderr.write(`${USAGE}\n`);
        return 2;
      }
      envFile = path.resolve(process.cwd(), next);
      index += 1;
    } else if (arg === '--help' || arg === '-h') {
      process.stdout.write(`${USAGE}\n`);
      return 0;
    } else {
      process.stderr.write(`Unknown option: ${arg}\n`);
      process.stderr.write(`${USAGE}\n`);
      return 2;
    }
  }

  // 1 — project guard
  try {
    resolveProjectName({ composeFileText: fs.readFileSync(COMPOSE_PATH, 'utf8'), env: process.env });
  } catch (error) {
    process.stderr.write(`${error.message}\n`);
    return 2;
  }

  // 2 — env file with real secrets
  if (!fs.existsSync(envFile)) {
    process.stderr.write(`Missing env file: ${envFile}\nRun \`npm run init-env\` to generate one.\n`);
    return 2;
  }
  const envMap = readEnvFile(envFile);
  const missing = SENSITIVE_KEYS.filter((key) => isPlaceholderValue(envMap?.get(key)));
  if (missing.length > 0) {
    process.stderr.write(
      `Env file ${envFile} still has placeholder or empty secrets: ${missing.join(', ')}\n` +
        'Run `npm run init-env` after removing the file.\n',
    );
    return 2;
  }

  // 3 — storage floor for the current stage (D-030)
  const drive = resolveDockerDrive(effectiveEnv(envMap));
  const storage = probeStorage(drive);
  const minimum = currentStageMinimumGiB();
  if (!storage.probed) {
    process.stderr.write(`Cannot measure free space on ${drive} (${storage.error ?? 'unknown error'})\n`);
    return 1;
  }
  if (storage.freeGiB < minimum) {
    process.stderr.write(
      `${drive} has ${storage.freeGiB} GiB free, below the ${minimum} GiB minimum for ${CURRENT_STAGE}. ` +
        'Infrastructure expansion stops here (D-030).\n',
    );
    return 1;
  }

  const composeBase = composeArgs({ repoRoot: REPO_ROOT, envFile });
  const compose = [...composeBase, 'up', '-d'];

  if (dryRun) {
    process.stdout.write(
      `${JSON.stringify(
        {
          project: COMPOSE_PROJECT,
          stage: CURRENT_STAGE,
          stageMinimumGiB: minimum,
          storage: { drive, freeGiB: storage.freeGiB },
          envFile,
          command: `docker ${compose.join(' ')}`,
          executed: false,
        },
        null,
        2,
      )}\n`,
    );
    return 0;
  }

  const started = spawnSync('docker', compose, { stdio: 'inherit' });
  if (started.status !== 0) {
    process.stderr.write(`docker compose up failed with exit code ${started.status}\n`);
    return 1;
  }

  const health = waitForHealthy(composeBase);
  if (!health.ok) {
    process.stderr.write('The database did not become healthy in time.\n');
    return 1;
  }

  const after = probeStorage(drive);
  process.stdout.write(
    `${JSON.stringify(
      {
        project: COMPOSE_PROJECT,
        container: health.row.Name ?? 'parcelproof-db',
        state: health.row.State ?? 'unknown',
        health: health.row.Health ?? 'unknown',
        publishedPorts: health.row.Publishers?.length ? health.row.Publishers : [],
        storage: { drive, freeGiBBefore: storage.freeGiB, freeGiBAfter: after.freeGiB },
      },
      null,
      2,
    )}\n`,
  );
  return 0;
}
