// B05 — the `seed` task contract.
// Exit codes: 0 seeded, 1 a step failed, 2 usage error or a refused environment.

import { test } from 'node:test';
import assert from 'node:assert/strict';
import { spawnSync } from 'node:child_process';
import { fileURLToPath } from 'node:url';
import path from 'node:path';

import { USAGE, parseArgs } from '../../scripts/tasks/seed.mjs';

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..', '..');
const TASK = path.join(ROOT, 'scripts', 'task.mjs');

function run(args) {
  const result = spawnSync(process.execPath, [TASK, ...args], {
    cwd: ROOT,
    encoding: 'utf8',
    timeout: 30000,
  });
  return { status: result.status, stdout: result.stdout ?? '', stderr: result.stderr ?? '' };
}

test('seed task: --check is parsed and writes nothing on its own', () => {
  assert.deepEqual(parseArgs(['--check']), { check: true, help: false });
  assert.deepEqual(parseArgs([]), { check: false, help: false });
});

test('seed task: an unknown option is rejected with usage text', () => {
  assert.throws(() => parseArgs(['--force']), /Unknown option: --force/);
  assert.match(USAGE, /Usage: node scripts\/task\.mjs seed/);
});

test('seed task: the usage text says sandbox-only', () => {
  assert.match(USAGE, /sandbox/);
});

test('seed task: an unknown option exits 2 and prints usage', () => {
  const { status, stderr } = run(['seed', '--force']);
  assert.equal(status, 2);
  assert.match(stderr, /Unknown option: --force/);
  assert.match(stderr, /Usage: node scripts\/task\.mjs seed/);
});

test('seed task: help exits 0 without touching Docker', () => {
  const { status, stdout } = run(['seed', '--help']);
  assert.equal(status, 0);
  assert.match(stdout, /Only PARCELPROOF_ENV=sandbox or test is accepted/);
});
