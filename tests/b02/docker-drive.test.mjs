// B02 — Docker drive resolution. The doctor and `up` measure free space on the
// drive that actually holds Docker Desktop's data disk.

import { test } from 'node:test';
import assert from 'node:assert/strict';
import { spawnSync } from 'node:child_process';
import { fileURLToPath } from 'node:url';
import path from 'node:path';
import { resolveDockerDrive, effectiveEnv } from '../../scripts/lib/probe.mjs';
import { readEnvFile } from '../../scripts/lib/env-file.mjs';

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..', '..');
const TASK = path.join(ROOT, 'scripts', 'task.mjs');

test('docker drive: PARCELPROOF_DOCKER_DRIVE overrides SystemDrive', () => {
  assert.equal(resolveDockerDrive({ PARCELPROOF_DOCKER_DRIVE: 'D:', SystemDrive: 'C:' }, 'win32'), 'D:');
});

test('docker drive: falls back to SystemDrive when unset or invalid', () => {
  assert.equal(resolveDockerDrive({ SystemDrive: 'C:' }, 'win32'), 'C:');
  assert.equal(resolveDockerDrive({ PARCELPROOF_DOCKER_DRIVE: 'not-a-drive', SystemDrive: 'C:' }, 'win32'), 'C:');
  assert.equal(resolveDockerDrive({}, 'win32'), 'C:');
});

test('docker drive: non-Windows platforms use the root', () => {
  assert.equal(resolveDockerDrive({ PARCELPROOF_DOCKER_DRIVE: 'D:' }, 'linux'), '/');
});

test('docker drive: the process environment wins over .env', () => {
  const envFile = new Map([
    ['PARCELPROOF_DOCKER_DRIVE', 'D:'],
    ['OTHER', 'from-file'],
  ]);
  const merged = effectiveEnv(envFile, { PARCELPROOF_DOCKER_DRIVE: 'E:' });
  assert.equal(merged.PARCELPROOF_DOCKER_DRIVE, 'E:');
  assert.equal(merged.OTHER, 'from-file');
});

test('docker drive: the doctor measures the configured drive', () => {
  const envFile = readEnvFile(path.join(ROOT, '.env'));
  const configured = envFile?.get('PARCELPROOF_DOCKER_DRIVE') ?? null;

  const result = spawnSync(process.execPath, [TASK, 'doctor', '--json'], {
    cwd: ROOT,
    encoding: 'utf8',
    timeout: 90000,
  });
  assert.equal(result.status, 0, result.stderr);
  const report = JSON.parse(result.stdout);

  if (configured) {
    assert.equal(report.storage.drive, configured.toUpperCase());
  } else {
    assert.equal(report.storage.drive, (process.env.SystemDrive ?? 'C:').toUpperCase());
  }
});
