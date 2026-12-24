// `migrate` task (B04) — apply Alembic migrations through the task runner.
//
// Runs inside the pinned image as `parcelproof_migrator`, in its own throwaway
// container (`api-migrate`, profile `tools`), so no request-serving container
// ever holds the migration identity.
//
// Exit codes: 0 success, 1 a step failed, 2 usage error.

import { spawnSync } from 'node:child_process';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { composeArgs } from '../lib/compose.mjs';
import { readEnvFile } from '../lib/env-file.mjs';

const HERE = path.dirname(fileURLToPath(import.meta.url));
const REPO_ROOT = path.resolve(HERE, '..', '..');
const ENV_PATH = path.join(REPO_ROOT, '.env');

export const USAGE = [
  'Usage: node scripts/task.mjs migrate [options]',
  '',
  'Options:',
  '  --check        report the applied revision and the code head, change nothing',
  '  --no-expect    do not record the head in PARCELPROOF_EXPECTED_SCHEMA_REVISION',
  '  --db <name>    target a different database name (for a clean-install test)',
  '  -h, --help     show this message',
  '',
  'Only PARCELPROOF_ENV=sandbox or test is accepted.',
].join('\n');

const SERVICE = 'api-migrate';
const EXPECT_KEY = 'PARCELPROOF_EXPECTED_SCHEMA_REVISION';
const ALLOWED_ENVIRONMENTS = new Set(['sandbox', 'test']);

export function parseArgs(argv = []) {
  const options = { check: false, expect: true, database: null, help: false };
  for (let index = 0; index < argv.length; index += 1) {
    const arg = argv[index];
    if (arg === '--check') options.check = true;
    else if (arg === '--no-expect') options.expect = false;
    else if (arg === '--help' || arg === '-h') options.help = true;
    else if (arg === '--db') {
      const next = argv[index + 1];
      if (!next || next.startsWith('--')) throw new Error('--db requires a database name');
      options.database = next;
      index += 1;
    } else throw new Error(`Unknown option: ${arg}`);
  }
  return options;
}

function compose(args, { database = null } = {}) {
  const runArgs = ['run', '--rm', '--no-deps'];
  if (database) runArgs.push('-e', `PARCELPROOF_DB_NAME=${database}`);
  runArgs.push(SERVICE, ...args);
  const argv = composeArgs({ repoRoot: REPO_ROOT, envFile: ENV_PATH, args: runArgs });
  return spawnSync('docker', argv, { cwd: REPO_ROOT, encoding: 'utf8', timeout: 600_000, env: process.env });
}

function report(name, result) {
  const output = `${result.stdout ?? ''}${result.stderr ?? ''}`.replace(/^.*Container parcelproof-api-migrate.*$/gm, '').trim();
  if (output) process.stdout.write(`${output}\n`);
  const ok = result.status === 0;
  process.stdout.write(`[${ok ? 'pass' : 'fail'}] ${name}\n`);
  return ok;
}

/** The revision ids Alembic reports, newest first, without the "(head)" marker. */
export function parseRevisions(output) {
  return String(output ?? '')
    .split(/\r?\n/)
    .map((line) => line.trim())
    .filter((line) => /^[0-9a-z_]+/.test(line) && !line.startsWith('INFO'))
    .map((line) => line.split(/\s+/)[0])
    .filter(Boolean);
}

/** Set one KEY=value in the git-ignored .env, replacing it if present. */
export function setEnvValue(filePath, key, value) {
  const original = fs.readFileSync(filePath, 'utf8');
  const pattern = new RegExp(`^${key}=.*$`, 'm');
  const replacement = `${key}=${value}`;
  const updated = pattern.test(original)
    ? original.replace(pattern, replacement)
    : `${original.replace(/\s*$/, '')}\n${replacement}\n`;
  fs.writeFileSync(filePath, updated, 'utf8');
  return updated !== original;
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
    process.stderr.write(`migrate refuses PARCELPROOF_ENV=${environment}; only sandbox or test\n`);
    return 2;
  }

  const head = compose(['python', '-m', 'alembic', 'heads'], { database: options.database });
  if (!report('alembic heads', head)) return 1;
  const headRevision = parseRevisions(head.stdout)[0] ?? null;

  if (options.check) {
    const current = compose(['python', '-m', 'alembic', 'current'], { database: options.database });
    if (!report('alembic current', current)) return 1;
    const applied = parseRevisions(current.stdout)[0] ?? null;
    const expected = (env.get(EXPECT_KEY) ?? '').trim() || null;
    process.stdout.write(
      `head=${headRevision ?? 'none'} applied=${applied ?? 'none'} expected=${expected ?? 'not set'}\n`,
    );
    const consistent = applied !== null && applied === headRevision && (expected === null || expected === applied);
    process.stdout.write(`[${consistent ? 'pass' : 'fail'}] revision consistency\n`);
    return consistent ? 0 : 1;
  }

  if (!report('alembic upgrade head', compose(['python', '-m', 'alembic', 'upgrade', 'head'], options))) return 1;

  if (options.expect && headRevision && !options.database) {
    const changed = setEnvValue(ENV_PATH, EXPECT_KEY, headRevision);
    process.stdout.write(
      `${changed ? 'updated' : 'confirmed'} ${EXPECT_KEY}=${headRevision} in .env\n`,
    );
  }
  return 0;
}
