// B01 — doctor CLI against the real host (read-only probes).
// A marker is injected through the environment and must never reach the output.

import { test } from 'node:test';
import assert from 'node:assert/strict';
import { spawnSync } from 'node:child_process';
import { fileURLToPath } from 'node:url';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { readEnvFile } from '../../scripts/lib/env-file.mjs';

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..', '..');
const TASK = path.join(ROOT, 'scripts', 'task.mjs');
const MARKER = 'pp-marker-4b81e2c6-DO-NOT-PRINT';

function run(args, extraEnv = {}) {
  const result = spawnSync(process.execPath, [TASK, 'doctor', ...args], {
    cwd: ROOT,
    encoding: 'utf8',
    timeout: 60000,
    env: { ...process.env, PARCELPROOF_APP_PASSWORD: MARKER, ...extraEnv },
  });
  return { status: result.status, stdout: result.stdout ?? '', stderr: result.stderr ?? '' };
}

test('doctor CLI: --json exits 0 and emits parseable JSON', () => {
  const { status, stdout, stderr } = run(['--json']);
  assert.equal(status, 0, `stderr: ${stderr}`);
  const report = JSON.parse(stdout);
  assert.equal(report.schemaVersion, 2);
  assert.equal(report.batch, 'B01');
  assert.equal(report.exitCode, 0);
  assert.ok(Array.isArray(report.checks));
  assert.ok(report.checks.length > 0);
  assert.ok(Array.isArray(report.tools));
  assert.ok(report.tools.some((tool) => tool.name === 'node'));
  assert.ok(report.ports.some((entry) => entry.port === 8443));
});

test('doctor CLI: text output exits 0 and is human readable', () => {
  const { status, stdout } = run([]);
  assert.equal(status, 0);
  assert.match(stdout, /ParcelProof doctor report/);
  assert.match(stdout, /Ports/);
  assert.match(stdout, /Storage/);
  assert.match(stdout, /exit code: 0/);
});

test('doctor CLI: the injected secret marker never appears in output', () => {
  const json = run(['--json']);
  const text = run([]);
  assert.equal(json.stdout.includes(MARKER), false);
  assert.equal(json.stderr.includes(MARKER), false);
  assert.equal(text.stdout.includes(MARKER), false);
  assert.equal(text.stderr.includes(MARKER), false);
});

test('doctor CLI: presence flags are reported without the value', () => {
  const { status, stdout } = run(['--json']);
  assert.equal(status, 0);
  const report = JSON.parse(stdout);
  const entry = report.env.secrets.find((s) => s.name === 'PARCELPROOF_APP_PASSWORD');
  assert.ok(entry, 'the injected key must be listed');
  assert.equal(entry.present, true);
  // A local .env takes precedence over the process environment, so either
  // source is correct depending on whether the operator has run `init-env`.
  assert.ok(
    ['env-file', 'process-env'].includes(entry.source),
    `unexpected source: ${entry.source}`,
  );
  assert.equal(JSON.stringify(report).includes(MARKER), false);

  // Whatever the effective secret is, it must not appear in the output.
  const envFile = readEnvFile(path.join(ROOT, '.env'));
  const effective = envFile?.get('PARCELPROOF_APP_PASSWORD');
  if (effective && effective.length >= 8) {
    assert.equal(stdout.includes(effective), false, 'the .env secret leaked into JSON output');
  }
});

test('doctor CLI: --out writes the same redacted JSON to disk', () => {
  const target = path.join(os.tmpdir(), `parcelproof-b01-doctor-${process.pid}.json`);
  fs.rmSync(target, { force: true });

  const { status, stdout } = run(['--json', '--out', target]);
  assert.equal(status, 0);
  assert.ok(fs.existsSync(target), 'evidence file must exist');
  const written = fs.readFileSync(target, 'utf8');
  assert.equal(written.includes(MARKER), false);
  assert.deepEqual(JSON.parse(written), JSON.parse(stdout));
  fs.rmSync(target, { force: true });
});

test('doctor CLI: an unknown option exits 2 with usage', () => {
  const { status, stderr } = run(['--nope']);
  assert.equal(status, 2);
  assert.match(stderr, /Unknown option: --nope/);
});

test('doctor CLI: --out without a path exits 2', () => {
  const { status, stderr } = run(['--out']);
  assert.equal(status, 2);
  assert.match(stderr, /--out requires a path/);
});
