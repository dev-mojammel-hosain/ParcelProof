// B02 — `init-env` generates local secrets into a git-ignored .env file.

import { test } from 'node:test';
import assert from 'node:assert/strict';
import { spawnSync } from 'node:child_process';
import { fileURLToPath } from 'node:url';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { parseEnvText, isPlaceholderValue, SENSITIVE_KEYS } from '../../scripts/lib/env-file.mjs';

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..', '..');
const TASK = path.join(ROOT, 'scripts', 'task.mjs');

function tmpFile() {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'parcelproof-env-'));
  return { dir, file: path.join(dir, '.env') };
}

function initEnv(args) {
  const result = spawnSync(process.execPath, [TASK, 'init-env', ...args], {
    cwd: ROOT,
    encoding: 'utf8',
    timeout: 30000,
  });
  return { status: result.status, stdout: result.stdout ?? '', stderr: result.stderr ?? '' };
}

test('init-env: writes every sensitive key with a generated, non-placeholder value', () => {
  const { dir, file } = tmpFile();
  const { status, stdout } = initEnv(['--out', file]);
  assert.equal(status, 0, stdout);

  const parsed = parseEnvText(fs.readFileSync(file, 'utf8'));
  for (const key of SENSITIVE_KEYS) {
    assert.ok(parsed.has(key), `missing ${key}`);
    assert.equal(isPlaceholderValue(parsed.get(key)), false, `${key} is still a placeholder`);
  }
  fs.rmSync(dir, { recursive: true, force: true });
});

test('init-env: generated secrets are distinct and high entropy', () => {
  const { dir, file } = tmpFile();
  initEnv(['--out', file]);
  const parsed = parseEnvText(fs.readFileSync(file, 'utf8'));
  const values = SENSITIVE_KEYS.map((key) => parsed.get(key));
  assert.equal(new Set(values).size, values.length, 'secrets must be unique');
  for (const value of values) {
    assert.ok(value.length >= 32, `secret too short (${value.length})`);
    assert.match(value, /^[A-Za-z0-9_-]+$/, 'base64url characters only');
  }
  fs.rmSync(dir, { recursive: true, force: true });
});

test('init-env: never prints a generated secret value', () => {
  const { dir, file } = tmpFile();
  const { status, stdout, stderr } = initEnv(['--out', file]);
  assert.equal(status, 0);
  const parsed = parseEnvText(fs.readFileSync(file, 'utf8'));
  for (const key of SENSITIVE_KEYS) {
    const value = parsed.get(key);
    assert.equal(stdout.includes(value), false, `${key} leaked to stdout`);
    assert.equal(stderr.includes(value), false, `${key} leaked to stderr`);
  }
  fs.rmSync(dir, { recursive: true, force: true });
});

test('init-env: refuses to overwrite an existing file and leaves it untouched', () => {
  const { dir, file } = tmpFile();
  fs.writeFileSync(file, 'SENTINEL=keep-me\n', 'utf8');
  const { status, stderr } = initEnv(['--out', file]);
  assert.equal(status, 2);
  assert.match(stderr, /already exists/);
  assert.equal(fs.readFileSync(file, 'utf8'), 'SENTINEL=keep-me\n');
  fs.rmSync(dir, { recursive: true, force: true });
});

test('init-env: keeps non-secret defaults from .env.example', () => {
  const { dir, file } = tmpFile();
  initEnv(['--out', file]);
  const parsed = parseEnvText(fs.readFileSync(file, 'utf8'));
  assert.equal(parsed.get('PARCELPROOF_ENV'), 'sandbox');
  assert.equal(parsed.get('GENERIC_TIMEZONE'), 'Asia/Dhaka');
  assert.equal(parsed.get('N8N_RUNNERS_MODE'), 'external');
  assert.equal(parsed.get('EXECUTIONS_DATA_SAVE_ON_SUCCESS'), 'none');
  fs.rmSync(dir, { recursive: true, force: true });
});

test('init-env: replaces the backup path placeholder with a location outside the repository', () => {
  const { dir, file } = tmpFile();
  initEnv(['--out', file]);
  const parsed = parseEnvText(fs.readFileSync(file, 'utf8'));
  const backupDir = parsed.get('BACKUP_DIR');
  assert.ok(backupDir && backupDir.length > 3);
  assert.equal(isPlaceholderValue(backupDir), false, 'BACKUP_DIR must not stay a placeholder');
  assert.equal(backupDir.startsWith(ROOT), false, 'backup dir must be outside the repository');
  fs.rmSync(dir, { recursive: true, force: true });
});

test('init-env: .env is ignored by git', () => {
  const result = spawnSync('git', ['check-ignore', '-q', '.env'], { cwd: ROOT });
  assert.equal(result.status, 0, '.env must be git-ignored');
});
