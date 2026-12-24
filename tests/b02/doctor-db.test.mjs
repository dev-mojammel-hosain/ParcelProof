// B02 — `doctor --db` reports the live database state; the default report is unchanged.

import { test } from 'node:test';
import assert from 'node:assert/strict';
import { spawnSync } from 'node:child_process';
import { fileURLToPath } from 'node:url';
import path from 'node:path';

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..', '..');
const TASK = path.join(ROOT, 'scripts', 'task.mjs');

function run(args) {
  const result = spawnSync(process.execPath, [TASK, 'doctor', ...args], {
    cwd: ROOT,
    encoding: 'utf8',
    timeout: 90000,
  });
  return { status: result.status, stdout: result.stdout ?? '', stderr: result.stderr ?? '' };
}

test('doctor --db: reports the live database and exits 0', () => {
  const { status, stdout, stderr } = run(['--db', '--json']);
  assert.equal(status, 0, stderr);
  const report = JSON.parse(stdout);
  assert.ok(report.database, 'database section missing');
  assert.equal(report.database.container, 'parcelproof-db');
  assert.equal(report.database.state, 'running');
  assert.equal(report.database.health, 'healthy');

  const databases = report.database.databases.map((entry) => `${entry.name}:${entry.owner}`);
  assert.deepEqual(databases, ['n8n:n8n_owner', 'parcelproof:parcelproof_owner']);
  assert.equal(report.database.roles.length, 5);
  assert.equal(report.database.schemaApp, true);
  assert.equal(report.database.schemaAppOwner, 'parcelproof_owner');

  for (const id of ['db:container', 'db:databases', 'db:roles', 'db:schema']) {
    const check = report.checks.find((entry) => entry.id === id);
    assert.ok(check, `missing check ${id}`);
    assert.equal(check.status, 'pass', `${id}: ${check.message}`);
  }
});

test('doctor without --db keeps the original report shape', () => {
  const { status, stdout } = run(['--json']);
  assert.equal(status, 0);
  const report = JSON.parse(stdout);
  assert.equal(Object.hasOwn(report, 'database'), false);
});
