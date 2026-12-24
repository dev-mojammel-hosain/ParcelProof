// `seed` task (B05) — create the sandbox identities through the task runner.
//
// Runs in a throwaway `api-seed` container (profile `tools`) as the application
// identity. Passwords come from the git-ignored .env; the seeder hashes them and
// never prints a value.
//
// Exit codes: 0 seeded, 1 a step failed, 2 usage error or a refused environment.

import { spawnSync } from 'node:child_process';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { composeArgs } from '../lib/compose.mjs';
import { readEnvFile } from '../lib/env-file.mjs';

const HERE = path.dirname(fileURLToPath(import.meta.url));
const REPO_ROOT = path.resolve(HERE, '..', '..');
const ENV_PATH = path.join(REPO_ROOT, '.env');

export const USAGE = [
  'Usage: node scripts/task.mjs seed [options]',
  '',
  'Options:',
  '  --check      report which identities exist and match; write nothing',
  '  -h, --help   show this message',
  '',
  'Creates one merchant, four sandbox identities (analyst, reviewer, lead,',
  'maintainer) and one automation credential. Safe to run repeatedly.',
  'Only PARCELPROOF_ENV=sandbox or test is accepted.',
].join('\n');

const SERVICE = 'api-seed';
const ALLOWED_ENVIRONMENTS = new Set(['sandbox', 'test']);

export function parseArgs(argv = []) {
  const options = { check: false, help: false };
  for (const arg of argv) {
    if (arg === '--check') options.check = true;
    else if (arg === '--help' || arg === '-h') options.help = true;
    else throw new Error(`Unknown option: ${arg}`);
  }
  return options;
}

function compose(args) {
  const argv = composeArgs({ repoRoot: REPO_ROOT, envFile: ENV_PATH, args });
  return spawnSync('docker', argv, { cwd: REPO_ROOT, encoding: 'utf8', timeout: 600_000, env: process.env });
}

export async function run(argv = []) {
  let options;
  try {
    options = parseArgs(argv);
  } catch (error) {
    process.stderr.write(`${error.message}\n${USAGE}\n`);
    return 2;
  }
  if (options.help) {
    process.stdout.write(`${USAGE}\n`);
    return 0;
  }

  const env = readEnvFile(ENV_PATH) ?? new Map();
  const environment = (env.get('PARCELPROOF_ENV') ?? 'sandbox').trim();
  if (!ALLOWED_ENVIRONMENTS.has(environment)) {
    process.stderr.write(`seed refuses PARCELPROOF_ENV=${environment}; only sandbox or test\n`);
    return 2;
  }

  const command = ['python', '-m', 'app.tools.seed'];
  if (options.check) command.push('--check');

  const result = compose(['run', '--rm', SERVICE, ...command]);
  const output = `${result.stdout ?? ''}${result.stderr ?? ''}`
    .replace(/^.*Container parcelproof-api-seed.*$/gm, '')
    .trim();
  if (output) process.stdout.write(`${output}\n`);

  const ok = result.status === 0;
  process.stdout.write(`[${ok ? 'pass' : 'fail'}] seed${options.check ? ' --check' : ''}\n`);
  return ok ? 0 : 1;
}
