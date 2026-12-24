// B03 — the API image must be pinned, unprivileged and free of secrets.

import { test } from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..', '..');
const DOCKERFILE = fs.readFileSync(path.join(ROOT, 'infra', 'api', 'Dockerfile'), 'utf8');
const IGNORE = fs.readFileSync(path.join(ROOT, 'services', 'api', '.dockerignore'), 'utf8');
const PYPROJECT = fs.readFileSync(path.join(ROOT, 'services', 'api', 'pyproject.toml'), 'utf8');

const instructions = DOCKERFILE.split(/\r?\n/)
  .map((line) => line.trim())
  .filter((line) => line.length > 0 && !line.startsWith('#'));

const argDefaults = new Map();
for (const line of instructions) {
  const match = /^ARG\s+([A-Z0-9_]+)=(\S+)/.exec(line);
  if (match) argDefaults.set(match[1], match[2]);
}

/** Replace `${NAME}` with the ARG default so the FROM line can be inspected. */
function resolveArgs(line) {
  return line.replace(/\$\{([A-Z0-9_]+)\}/g, (_, name) => argDefaults.get(name) ?? '');
}

// `FROM base AS test` builds on an earlier stage rather than pulling an image.
const stageNames = new Set(
  instructions
    .map((line) => /^FROM\s+\S+\s+AS\s+(\S+)$/i.exec(line)?.[1])
    .filter(Boolean)
    .map((name) => name.toLowerCase()),
);

test('the base image is pinned by digest, never a floating tag', () => {
  const fromLines = instructions.filter((line) => /^FROM\s/.test(line));
  assert.ok(fromLines.length >= 2, 'expected a base stage and a test stage');

  for (const line of fromLines) {
    const image = /^FROM\s+(\S+)/i.exec(line)?.[1] ?? '';
    if (stageNames.has(image.toLowerCase())) continue;

    const resolved = resolveArgs(line);
    assert.match(resolved, /@sha256:[0-9a-f]{64}/, `unpinned base image: ${line}`);
    assert.equal(/:latest\b/.test(resolved), false, `floating tag in "${line}"`);
  }
});

test('the publisher digest matches the pinned dependency decision (D-004)', () => {
  assert.match(
    DOCKERFILE,
    /python:3\.13-slim@sha256:8ecf205d1da0963036b80808e1d91b2a92c6eb305ecf9e663b5b4934e33d0f1f/,
  );
});

test('the runtime user is unprivileged', () => {
  assert.match(DOCKERFILE, /useradd --uid 10001/);
  assert.match(DOCKERFILE, /^USER 10001:10001$/m);
  assert.equal(/^USER root$/m.test(DOCKERFILE.replace(/FROM base AS test[\s\S]*/, '')), false);
});

test('there is a separate test stage used by the check task', () => {
  assert.match(DOCKERFILE, /FROM base AS test/);
  assert.match(DOCKERFILE, /\[dev\]/, 'the test stage must install the dev extras');
});

test('pip installs without leaving a cache in the layer', () => {
  const pipLines = instructions.filter((line) => line.startsWith('RUN pip install'));
  assert.ok(pipLines.length >= 1);
  for (const line of pipLines) {
    assert.match(line, /--no-cache-dir/, `missing --no-cache-dir: ${line}`);
  }
});

test('the image carries no secret', () => {
  for (const forbidden of ['API_SESSION_SECRET=', 'API_CSRF_SECRET=', 'PARCELPROOF_APP_PASSWORD=']) {
    assert.equal(DOCKERFILE.includes(forbidden), false, `Dockerfile must not set ${forbidden}`);
  }
  assert.equal(/^ARG .*(SECRET|PASSWORD|TOKEN)/m.test(DOCKERFILE), false);
});

test('the build context excludes .env and caches', () => {
  const patterns = IGNORE.split(/\r?\n/).map((line) => line.trim());
  for (const required of ['.env', '**/__pycache__', '.pytest_cache']) {
    assert.ok(patterns.includes(required), `.dockerignore must exclude ${required}`);
  }
});

test('the Python requirement matches the image interpreter', () => {
  assert.match(PYPROJECT, /requires-python = ">=3\.13,<3\.14"/);
});

test('every runtime dependency is pinned to an exact version', () => {
  const block = /dependencies = \[([\s\S]*?)\n\]/.exec(PYPROJECT)?.[1] ?? '';
  const entries = block
    .split(/\r?\n/)
    .map((line) => line.trim().replace(/,$/, '').replace(/^"|"$/g, ''))
    .filter(Boolean);

  assert.ok(entries.length >= 5, 'expected the runtime dependency list');
  for (const entry of entries) {
    assert.match(entry, /^[A-Za-z0-9_.\-[\]]+==\d+\.\d+\.\d+$/, `unpinned dependency: ${entry}`);
  }
});
