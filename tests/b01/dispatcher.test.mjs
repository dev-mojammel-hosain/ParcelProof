// B01 — task dispatcher contract.
// Exit codes: 0 success, 1 doctor failure, 2 usage error / unknown / deferred.

import { test } from 'node:test';
import assert from 'node:assert/strict';
import { spawnSync } from 'node:child_process';
import { fileURLToPath } from 'node:url';
import path from 'node:path';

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

test('dispatcher: no arguments is a usage error with exit 2', () => {
  const { status, stderr } = run([]);
  assert.equal(status, 2);
  assert.match(stderr, /Usage:/);
  assert.match(stderr, /doctor/);
});

test('dispatcher: help exits 0 and lists tasks with their batch', () => {
  const { status, stdout } = run(['help']);
  assert.equal(status, 0);
  assert.match(stdout, /Usage:/);
  assert.match(stdout, /doctor\s+B01/);
  assert.match(stdout, /migrate\s+B04/);
});

test('dispatcher: an unknown task exits 2 and names the task', () => {
  const { status, stderr } = run(['definitely-not-a-task']);
  assert.equal(status, 2);
  assert.match(stderr, /Unknown task: definitely-not-a-task/);
  assert.match(stderr, /Usage:/);
});

// Tasks still owned by a future batch. `check` left this list in B03, `migrate`
// in B04 and `seed` in B05, when each became implemented; the assertions below
// keep that shift honest.
const DEFERRED = [
  ['probe-egress', 'B07'],
  ['fixtures', 'B08'],
  ['workflows', 'B14'],
  ['e2e', 'B18'],
  ['replay', 'B25'],
  ['perf', 'B27'],
  ['scan', 'B28'],
  ['heartbeat', 'B29'],
  ['demo', 'B30'],
  ['backup', 'B30'],
  ['restore-check', 'B30'],
];

for (const [task, batch] of DEFERRED) {
  test(`dispatcher: deferred task "${task}" exits 2 and names batch ${batch}`, () => {
    const { status, stderr } = run([task]);
    assert.equal(status, 2);
    assert.match(stderr, new RegExp(`not implemented yet[\\s\\S]*${batch}`));
  });
}

test('dispatcher: "check" is implemented and no longer reported as deferred', () => {
  const { status, stdout, stderr } = run(['check', '--help']);

  assert.equal(status, 0);
  assert.match(stdout, /Usage: node scripts\/task\.mjs check/);
  assert.equal(/not implemented yet/.test(stderr), false);
});

test('dispatcher: "migrate" is implemented and no longer reported as deferred', () => {
  const { status, stdout, stderr } = run(['migrate', '--help']);

  assert.equal(status, 0);
  assert.match(stdout, /Usage: node scripts\/task\.mjs migrate/);
  assert.equal(/not implemented yet/.test(stderr), false);
});

test('dispatcher: "seed" is implemented and no longer reported as deferred', () => {
  const { status, stdout, stderr } = run(['seed', '--help']);

  assert.equal(status, 0);
  assert.match(stdout, /Usage: node scripts\/task\.mjs seed/);
  assert.equal(/not implemented yet/.test(stderr), false);
});

test('dispatcher: a leading -- separator is ignored', () => {
  const { status, stderr } = run(['--', 'nope']);
  assert.equal(status, 2);
  assert.match(stderr, /Unknown task: nope/);
});
