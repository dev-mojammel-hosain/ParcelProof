// B01 — doctor core: evaluation rules, stable JSON and secret removal.
// Failure paths use simulated snapshots, never a real occupied port or full disk.

import { test } from 'node:test';
import assert from 'node:assert/strict';
import {
  evaluateDoctor,
  renderJson,
  renderText,
  REPORT_SCHEMA_VERSION,
} from '../../scripts/lib/doctor-core.mjs';
import { makeSnapshot, withTool, withPort, checksWithStatus } from './helpers/snapshot.mjs';

const MARKER = 'pp-marker-9f3c7a1e-DO-NOT-PRINT';

test('doctor core: a healthy host passes with exit 0', () => {
  const { report, exitCode } = evaluateDoctor(makeSnapshot());
  assert.equal(exitCode, 0);
  assert.equal(report.exitCode, 0);
  assert.equal(checksWithStatus(report, 'fail').length, 0);
  assert.equal(report.schemaVersion, REPORT_SCHEMA_VERSION);
  assert.equal(report.batch, 'B01');
});

test('doctor core: a missing required tool fails with exit 1 and names the tool', () => {
  const snapshot = withTool(makeSnapshot(), 'node', { present: false, version: null });
  const { report, exitCode } = evaluateDoctor(snapshot);
  assert.equal(exitCode, 1);
  const failed = checksWithStatus(report, 'fail');
  assert.equal(failed.length, 1);
  assert.match(failed[0].message, /node/);
  assert.equal(failed[0].id, 'tool:node');
});

test('doctor core: a missing advisory tool warns but still exits 0', () => {
  const snapshot = withTool(makeSnapshot(), 'npm', { present: false, version: null });
  const { report, exitCode } = evaluateDoctor(snapshot);
  assert.equal(exitCode, 0);
  const warned = checksWithStatus(report, 'warn');
  assert.ok(warned.some((check) => check.id === 'tool:npm'));
});

test('doctor core: an occupied port fails with exit 1 and names the port', () => {
  const snapshot = withPort(makeSnapshot(), 8443, { available: false });
  const { report, exitCode } = evaluateDoctor(snapshot);
  assert.equal(exitCode, 1);
  const failed = checksWithStatus(report, 'fail');
  assert.equal(failed.length, 1);
  assert.match(failed[0].message, /8443/);
  assert.equal(failed[0].id, 'port:8443');
});

test('doctor core: free space below 10 GiB fails with exit 1 (B01 failure rule)', () => {
  const snapshot = makeSnapshot({ storage: { freeGiB: 9.4 } });
  const { report, exitCode } = evaluateDoctor(snapshot);
  assert.equal(exitCode, 1);
  const failed = checksWithStatus(report, 'fail');
  assert.equal(failed.length, 1);
  assert.equal(failed[0].id, 'storage');
  assert.match(failed[0].message, /below the 10 GiB B01 failure threshold/);
});

test('doctor core: 10-20 GiB warns about the B02/B07 readiness target but exits 0', () => {
  const snapshot = makeSnapshot({ storage: { freeGiB: 17.47 } });
  const { report, exitCode } = evaluateDoctor(snapshot);
  assert.equal(exitCode, 0);
  const storage = report.checks.find((check) => check.id === 'storage');
  assert.equal(storage.status, 'warn');
  assert.match(storage.message, /20 GiB/);
  assert.match(storage.message, /B02/);
  assert.equal(report.storage.failBelowGiB, 10);
  assert.equal(report.storage.readinessTargetGiB, 20);
});

test('doctor core: free space at or above 20 GiB passes with no storage warning', () => {
  const snapshot = makeSnapshot({ storage: { freeGiB: 24.2 } });
  const { report, exitCode } = evaluateDoctor(snapshot);
  assert.equal(exitCode, 0);
  const storage = report.checks.find((check) => check.id === 'storage');
  assert.equal(storage.status, 'pass');
});

test('doctor core: an unreachable Docker daemon fails with exit 1', () => {
  const snapshot = makeSnapshot({
    docker: { daemonReachable: false, serverVersion: null, containers: [], foreignCount: 0, error: 'timeout' },
  });
  const { report, exitCode } = evaluateDoctor(snapshot);
  assert.equal(exitCode, 1);
  const failed = checksWithStatus(report, 'fail');
  assert.ok(failed.some((check) => check.id === 'docker-daemon'));
});

test('doctor core: JSON is byte-stable for identical input', () => {
  const snapshot = makeSnapshot();
  const first = renderJson(evaluateDoctor(snapshot).report);
  const second = renderJson(evaluateDoctor(snapshot).report);
  assert.equal(first, second);
  assert.deepEqual(JSON.parse(first), JSON.parse(second));
});

test('doctor core: top-level JSON keys keep their contract order', () => {
  const report = evaluateDoctor(makeSnapshot()).report;
  assert.deepEqual(Object.keys(report), [
    'schemaVersion',
    'batch',
    'generatedAt',
    'host',
    'tools',
    'ports',
    'storage',
    'readiness',
    'docker',
    'wsl',
    'env',
    'checks',
    'summary',
    'exitCode',
  ]);
});

test('doctor core: summary counts match the checks array', () => {
  const { report } = evaluateDoctor(makeSnapshot());
  const counts = { pass: 0, warn: 0, fail: 0, info: 0 };
  for (const check of report.checks) counts[check.status] += 1;
  assert.deepEqual(report.summary, counts);
  assert.equal(report.summary.fail, 0);
});

test('doctor core: secret values are never present in the report object', () => {
  const snapshot = makeSnapshot({
    env: {
      filePresent: true,
      secrets: [{ name: 'PARCELPROOF_APP_PASSWORD', present: true, source: 'env-file' }],
    },
  });
  const { report } = evaluateDoctor(snapshot);
  for (const secret of report.env.secrets) {
    assert.equal(Object.hasOwn(secret, 'value'), false);
    assert.equal(Object.hasOwn(secret, 'raw'), false);
  }
});

test('doctor core: a leaked secret value is removed from JSON and text output', () => {
  // Simulate a probe that echoed a secret into a message field.
  const snapshot = withTool(makeSnapshot(), 'docker', {
    present: false,
    version: null,
    note: `command failed: password=${MARKER}`,
  });
  const { report } = evaluateDoctor(snapshot);

  const json = renderJson(report, [MARKER]);
  const text = renderText(report, [MARKER]);

  assert.equal(json.includes(MARKER), false, 'marker must not survive in JSON');
  assert.equal(text.includes(MARKER), false, 'marker must not survive in text');
  assert.match(json, /\[REDACTED\]/);
  assert.match(text, /\[REDACTED\]/);
});

test('doctor core: redaction ignores empty and very short values', () => {
  const { report } = evaluateDoctor(makeSnapshot());
  const json = renderJson(report, ['', 'a', null, undefined]);
  assert.doesNotThrow(() => JSON.parse(json));
  assert.equal(json.includes('[REDACTED]'), false);
});

