// B03 — the `check` task is the local gate (D-020): argument parsing, path
// mapping and the usage contract.

import { test } from 'node:test';
import assert from 'node:assert/strict';
import { spawnSync } from 'node:child_process';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { parseArgs, toContainerPath } from '../../scripts/tasks/check.mjs';

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..', '..');
const TASK = path.join(ROOT, 'scripts', 'task.mjs');

test('the default run is the whole gate', () => {
  const options = parseArgs([]);
  assert.equal(options.mode, 'all');
  assert.deepEqual(options.paths, []);
  assert.equal(options.update, false);
});

test('each selector narrows the gate', () => {
  assert.equal(parseArgs(['--contract']).mode, 'contract');
  assert.equal(parseArgs(['--lint']).mode, 'lint');
  assert.equal(parseArgs(['--tests']).mode, 'tests');
  assert.equal(parseArgs(['--all']).mode, 'all');
  assert.equal(parseArgs(['--help']).mode, 'help');
});

test('a bare path means "run these tests"', () => {
  const options = parseArgs(['services/api/tests/test_health.py']);
  assert.equal(options.mode, 'tests');
  assert.deepEqual(options.paths, ['tests/test_health.py']);
});

test('container paths are mapped from the repository layout', () => {
  assert.equal(toContainerPath('services/api/tests/test_health.py'), 'tests/test_health.py');
  assert.equal(toContainerPath('services\\api\\tests\\test_openapi.py'), 'tests/test_openapi.py');
  assert.equal(toContainerPath('tests/test_health.py'), 'tests/test_health.py');
  assert.equal(toContainerPath('tests/test_health.py::test_live'), 'tests/test_health.py::test_live');
});

test('an unknown option is rejected', () => {
  assert.throws(() => parseArgs(['--nope']), /Unknown option/);
});

test('the task runner reports usage misuse with exit code 2', () => {
  const result = spawnSync(process.execPath, [TASK, 'check', '--nope'], {
    cwd: ROOT,
    encoding: 'utf8',
    timeout: 60000,
  });

  assert.equal(result.status, 2);
  assert.match(result.stderr, /Unknown option/);
  assert.match(result.stderr, /Usage: node scripts\/task\.mjs check/);
});

test('check is implemented and no longer reported as not implemented', () => {
  const result = spawnSync(process.execPath, [TASK, 'help'], { cwd: ROOT, encoding: 'utf8', timeout: 60000 });

  assert.equal(result.status, 0);
  const line = result.stdout.split(/\r?\n/).find((entry) => entry.trim().startsWith('check'));
  assert.ok(line, 'check is missing from the task list');
  assert.equal(line.includes('not implemented'), false);
});
