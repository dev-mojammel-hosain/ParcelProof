// B03 — no real secret may appear in the API source, the contracts or the
// image definition. Values are read from the git-ignored .env and only ever
// compared, never printed.

import { test } from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { readEnvFile, SENSITIVE_KEYS } from '../../scripts/lib/env-file.mjs';

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..', '..');
const env = readEnvFile(path.join(ROOT, '.env')) ?? new Map();

function filesUnder(...segments) {
  const start = path.join(ROOT, ...segments);
  const found = [];
  const walk = (directory) => {
    for (const entry of fs.readdirSync(directory, { withFileTypes: true })) {
      const full = path.join(directory, entry.name);
      if (entry.isDirectory()) walk(full);
      else found.push(full);
    }
  };
  walk(start);
  return found;
}

const scanned = [
  ...filesUnder('services', 'api'),
  ...filesUnder('contracts'),
  path.join(ROOT, 'infra', 'api', 'Dockerfile'),
  path.join(ROOT, 'infra', 'compose', 'compose.yaml'),
].filter((file) => !file.endsWith('.pyc'));

test('.env exists and supplies the sensitive values', () => {
  assert.ok(env.size > 0, 'run `npm run init-env` first');
  const present = SENSITIVE_KEYS.filter((key) => (env.get(key) ?? '').length >= 8);
  assert.ok(present.length >= 15, 'expected every sensitive key in .env');
});

test('no real secret value appears in the API source, contracts or infrastructure', () => {
  const secrets = SENSITIVE_KEYS.map((key) => env.get(key))
    .filter((value) => typeof value === 'string' && value.length >= 8)
    .map((value) => value.trim());

  for (const file of scanned) {
    const text = fs.readFileSync(file, 'utf8');
    for (const secret of secrets) {
      assert.equal(
        text.includes(secret),
        false,
        `${path.relative(ROOT, file)} contains a live secret value (${secret.length} characters)`,
      );
    }
  }
});

test('no .env file was copied into the API build context', () => {
  const offenders = filesUnder('services', 'api').filter((file) => path.basename(file).startsWith('.env'));
  assert.deepEqual(offenders.map((file) => path.relative(ROOT, file)), []);
});

test('no DSN with inline credentials is written into tracked files', () => {
  const pattern = /postgresql(\+psycopg)?:\/\/[^\s"'@]+:[^\s"'@]+@/;
  // Test fixtures deliberately contain fake DSNs to prove redaction; the
  // secret-value scan above still covers them.
  const inScope = scanned.filter((file) => !file.includes(`${path.sep}tests${path.sep}`));

  for (const file of inScope) {
    const text = fs.readFileSync(file, 'utf8');
    assert.equal(pattern.test(text), false, `${path.relative(ROOT, file)} contains a credentialed DSN`);
  }
});

test('the API settings never default a secret', () => {
  const config = fs.readFileSync(path.join(ROOT, 'services', 'api', 'app', 'config.py'), 'utf8');

  // A default would let the service boot without a configured secret.
  assert.equal(/session_secret\s*:\s*SecretStr\s*=/.test(config), false);
  assert.equal(/csrf_secret\s*:\s*SecretStr\s*=/.test(config), false);
  assert.match(config, /REQUIRED_KEYS/);
});
