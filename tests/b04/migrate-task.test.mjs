// B04 — the `migrate` task contract: argument parsing, revision parsing and the
// safe `.env` writer. The database work is covered by live-migration.test.mjs.

import { test } from 'node:test';
import assert from 'node:assert/strict';
import { spawnSync } from 'node:child_process';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { parseArgs, parseRevisions, setEnvValue } from '../../scripts/tasks/migrate.mjs';

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..', '..');
const TASK = path.join(ROOT, 'scripts', 'task.mjs');

test('the default run applies migrations and records the expectation', () => {
  const options = parseArgs([]);
  assert.deepEqual(options, { check: false, expect: true, database: null, help: false });
});

test('--check reports without changing anything', () => {
  assert.equal(parseArgs(['--check']).check, true);
});

test('--no-expect leaves .env alone', () => {
  assert.equal(parseArgs(['--no-expect']).expect, false);
});

test('--db targets a named database', () => {
  assert.equal(parseArgs(['--db', 'parcelproof_b04_clean']).database, 'parcelproof_b04_clean');
});

test('an unknown option is rejected', () => {
  assert.throws(() => parseArgs(['--drop-everything']), /Unknown option/);
  assert.throws(() => parseArgs(['--db']), /requires a database name/);
});

test('revision lines are parsed without the head marker', () => {
  assert.deepEqual(parseRevisions('bcf44cc3e960 (head)\n'), ['bcf44cc3e960']);
  assert.deepEqual(parseRevisions('INFO [alembic] something\nbcf44cc3e960\n'), ['bcf44cc3e960']);
  assert.deepEqual(parseRevisions(''), []);
});

test('the env writer replaces a key and appends a missing one', () => {
  const file = path.join(fs.mkdtempSync(path.join(os.tmpdir(), 'pp-env-')), '.env');
  try {
    fs.writeFileSync(file, 'A=1\nPARCELPROOF_EXPECTED_SCHEMA_REVISION=old\nB=2\n', 'utf8');

    assert.equal(setEnvValue(file, 'PARCELPROOF_EXPECTED_SCHEMA_REVISION', 'new'), true);
    let text = fs.readFileSync(file, 'utf8');
    assert.match(text, /^PARCELPROOF_EXPECTED_SCHEMA_REVISION=new$/m);
    assert.equal(text.includes('=old'), false);
    assert.match(text, /^A=1$/m);
    assert.match(text, /^B=2$/m);

    assert.equal(setEnvValue(file, 'PARCELPROOF_DOCKER_DRIVE', 'D:'), true);
    text = fs.readFileSync(file, 'utf8');
    assert.match(text, /^PARCELPROOF_DOCKER_DRIVE=D:$/m);

    assert.equal(setEnvValue(file, 'PARCELPROOF_DOCKER_DRIVE', 'D:'), false, 'idempotent');
  } finally {
    fs.rmSync(path.dirname(file), { recursive: true, force: true });
  }
});

test('the task runner reports usage misuse with exit code 2', () => {
  const result = spawnSync(process.execPath, [TASK, 'migrate', '--nope'], {
    cwd: ROOT,
    encoding: 'utf8',
    timeout: 60000,
  });

  assert.equal(result.status, 2);
  assert.match(result.stderr, /Unknown option/);
  assert.match(result.stderr, /Usage: node scripts\/task\.mjs migrate/);
});

test('migrate is implemented and no longer reported as deferred', () => {
  const result = spawnSync(process.execPath, [TASK, 'help'], { cwd: ROOT, encoding: 'utf8', timeout: 60000 });

  assert.equal(result.status, 0);
  const line = result.stdout.split(/\r?\n/).find((entry) => entry.trim().startsWith('migrate'));
  assert.ok(line, 'migrate is missing from the task list');
  assert.equal(line.includes('not implemented'), false);
});
