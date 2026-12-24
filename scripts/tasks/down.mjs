// `down` — stop the ParcelProof sandbox stack. Never removes volumes.
//
// Exit codes: 0 stopped (or dry-run printed), 1 docker failed, 2 usage/guard error.

import { spawnSync } from 'node:child_process';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { COMPOSE_PROJECT, assertNoVolumeRemoval, composeArgs, resolveProjectName } from '../lib/compose.mjs';

const HERE = path.dirname(fileURLToPath(import.meta.url));
const REPO_ROOT = path.resolve(HERE, '..', '..');
const COMPOSE_PATH = path.join(REPO_ROOT, 'infra', 'compose', 'compose.yaml');

export const USAGE = 'Usage: node scripts/task.mjs down [--dry-run]';

export async function run(argv = []) {
  let dryRun = false;

  for (const arg of argv) {
    if (arg === '--dry-run') {
      dryRun = true;
    } else if (arg === '--help' || arg === '-h') {
      process.stdout.write(`${USAGE}\n`);
      return 0;
    } else {
      process.stderr.write(`Unknown option: ${arg}\n`);
      process.stderr.write(`${USAGE}\n`);
      return 2;
    }
  }

  try {
    resolveProjectName({ composeFileText: fs.readFileSync(COMPOSE_PATH, 'utf8'), env: process.env });
  } catch (error) {
    process.stderr.write(`${error.message}\n`);
    return 2;
  }

  const envFile = path.join(REPO_ROOT, '.env');
  const args = assertNoVolumeRemoval(['down']);

  const compose = composeArgs({
    repoRoot: REPO_ROOT,
    envFile: fs.existsSync(envFile) ? envFile : null,
    args,
  });

  if (dryRun) {
    process.stdout.write(
      `${JSON.stringify(
        {
          project: COMPOSE_PROJECT,
          command: `docker ${compose.join(' ')}`,
          preservesVolumes: true,
          executed: false,
        },
        null,
        2,
      )}\n`,
    );
    return 0;
  }

  const stopped = spawnSync('docker', compose, { stdio: 'inherit' });
  if (stopped.status !== 0) {
    process.stderr.write(`docker compose down failed with exit code ${stopped.status}\n`);
    return 1;
  }

  process.stdout.write('Stopped. Volumes were preserved (no -v / --volumes flag is ever passed).\n');
  return 0;
}
