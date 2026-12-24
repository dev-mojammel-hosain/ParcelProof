// B01 — .env.example must be placeholder-only and complete enough for B02-B30.

import { test } from 'node:test';
import assert from 'node:assert/strict';
import { fileURLToPath } from 'node:url';
import fs from 'node:fs';
import path from 'node:path';
import {
  parseEnvText,
  isPlaceholderValue,
  SENSITIVE_KEYS,
} from '../../scripts/lib/env-file.mjs';

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..', '..');
const EXAMPLE = path.join(ROOT, '.env.example');
const GITIGNORE = path.join(ROOT, '.gitignore');

const text = fs.readFileSync(EXAMPLE, 'utf8');
const parsed = parseEnvText(text);

test('.env.example: every non-comment line is KEY=value', () => {
  const lines = text.split(/\r?\n/);
  for (const [index, line] of lines.entries()) {
    const trimmed = line.trim();
    if (trimmed === '' || trimmed.startsWith('#')) continue;
    assert.match(trimmed, /^[A-Z][A-Z0-9_]*=/, `line ${index + 1}: ${trimmed}`);
  }
});

test('.env.example: every sensitive key exists and holds a placeholder', () => {
  assert.ok(SENSITIVE_KEYS.length >= 15);
  for (const key of SENSITIVE_KEYS) {
    assert.ok(parsed.has(key), `missing sensitive key ${key}`);
    const value = parsed.get(key);
    assert.ok(
      isPlaceholderValue(value),
      `${key} must be a placeholder, found a non-placeholder value`,
    );
  }
});

test('.env.example: no value looks like a real high-entropy secret', () => {
  for (const [key, value] of parsed) {
    assert.equal(/^[A-Fa-f0-9]{32,}$/.test(value), false, `${key} looks like a hex secret`);
    assert.equal(/^[A-Za-z0-9+/=]{32,}$/.test(value), false, `${key} looks like a base64 secret`);
    assert.equal(/^(sk|pk|ghp|xox[bp])[-_]/.test(value), false, `${key} looks like a vendor token`);
  }
});

test('.env.example: required non-secret defaults are present', () => {
  assert.equal(parsed.get('PARCELPROOF_ENV'), 'sandbox');
  assert.equal(parsed.get('GENERIC_TIMEZONE'), 'Asia/Dhaka');
  assert.equal(parsed.get('N8N_RUNNERS_MODE'), 'external');
  assert.equal(parsed.get('EXECUTIONS_DATA_SAVE_ON_SUCCESS'), 'none');
  assert.equal(parsed.get('EXECUTIONS_DATA_SAVE_ON_ERROR'), 'none');
  assert.equal(parsed.get('N8N_SSRF_PROTECTION_ENABLED'), 'true');
  assert.equal(parsed.get('MODEL_SUGGESTIONS_ENABLED'), 'false');
  assert.equal(parsed.get('API_PORT'), '8000');
});

test('.env.example: covers every service group the plan names', () => {
  for (const key of [
    'POSTGRES_HOST',
    'PARCELPROOF_OWNER_USER',
    'PARCELPROOF_MIGRATOR_USER',
    'PARCELPROOF_APP_USER',
    'PARCELPROOF_MAINT_USER',
    'N8N_DB_NAME',
    'N8N_ENCRYPTION_KEY',
    'N8N_RUNNERS_AUTH_TOKEN',
    'API_SESSION_SECRET',
    'API_CSRF_SECRET',
    'SEED_ANALYST_PASSWORD',
    'SEED_REVIEWER_PASSWORD',
    'DESK_HOST_PORT',
  ]) {
    assert.ok(parsed.has(key), `missing ${key}`);
  }
});

test('.gitignore: .env is ignored but .env.example is kept', () => {
  const ignore = fs.readFileSync(GITIGNORE, 'utf8');
  assert.match(ignore, /^\.env$/m);
  assert.match(ignore, /^!\.env\.example$/m);
});
