// B02 — project-scoped up/down guards. These tests never start or stop anything.

import { test, before, after } from 'node:test';
import assert from 'node:assert/strict';
import { spawnSync } from 'node:child_process';
import { fileURLToPath } from 'node:url';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import {
  COMPOSE_PROJECT,
  declaredProjectName,
  resolveProjectName,
  composeArgs,
  assertNoVolumeRemoval,
} from '../../scripts/lib/compose.mjs';

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..', '..');
const TASK = path.join(ROOT, 'scripts', 'task.mjs');
const COMPOSE_TEXT = fs.readFileSync(path.join(ROOT, 'infra', 'compose', 'compose.yaml'), 'utf8');

// Hermetic env file so the dry-run tests do not depend on a developer's .env.
let tmpDir;
let tmpEnv;

before(() => {
  tmpDir = fs.mkdtempSync(path.join(os.tmpdir(), 'parcelproof-guard-'));
  tmpEnv = path.join(tmpDir, '.env');
  const generated = spawnSync(process.execPath, [TASK, 'init-env', '--out', tmpEnv], {
    cwd: ROOT,
    encoding: 'utf8',
    timeout: 30000,
  });
  assert.equal(generated.status, 0, `init-env failed: ${generated.stderr}`);
});

after(() => {
  if (tmpDir) fs.rmSync(tmpDir, { recursive: true, force: true });
});

function run(args, env = {}) {
  const result = spawnSync(process.execPath, [TASK, ...args], {
    cwd: ROOT,
    encoding: 'utf8',
    timeout: 30000,
    env: { ...process.env, ...env },
  });
  return { status: result.status, stdout: result.stdout ?? '', stderr: result.stderr ?? '' };
}

test('compose guard: the compose file declares the parcelproof project', () => {
  assert.equal(declaredProjectName(COMPOSE_TEXT), COMPOSE_PROJECT);
  assert.equal(resolveProjectName({ composeFileText: COMPOSE_TEXT, env: {} }), 'parcelproof');
});

test('compose guard: a foreign COMPOSE_PROJECT_NAME is refused', () => {
  assert.throws(
    () => resolveProjectName({ composeFileText: COMPOSE_TEXT, env: { COMPOSE_PROJECT_NAME: 'flowforge' } }),
    /only operates on "parcelproof"/,
  );
});

test('compose guard: a compose file declaring another project is refused', () => {
  assert.throws(
    () => resolveProjectName({ composeFileText: 'name: flowforge\n', env: {} }),
    /only operates on "parcelproof"/,
  );
  assert.throws(
    () => resolveProjectName({ composeFileText: 'services: {}\n', env: {} }),
    /only operates on "parcelproof"/,
  );
});

test('compose guard: compose argv is always pinned to the parcelproof project', () => {
  const args = composeArgs({ repoRoot: ROOT, envFile: '.env', args: ['up', '-d'] });
  assert.deepEqual(args.slice(0, 3), ['compose', '-p', 'parcelproof']);
  assert.ok(args.includes('--env-file'));
  assert.ok(args.slice(-2).join(' ') === 'up -d');
});

test('compose guard: volume removal flags are rejected', () => {
  assert.throws(() => assertNoVolumeRemoval(['down', '-v']), /not permitted/);
  assert.throws(() => assertNoVolumeRemoval(['down', '--volumes']), /not permitted/);
  assert.doesNotThrow(() => assertNoVolumeRemoval(['down']));
});

test('up --dry-run exits 0 and prints a project-scoped command without running it', () => {
  const { status, stdout } = run(['up', '--dry-run', '--env-path', tmpEnv]);
  assert.equal(status, 0, stdout);
  const plan = JSON.parse(stdout);
  assert.equal(plan.project, 'parcelproof');
  assert.match(plan.command, /compose -p parcelproof/);
  assert.match(plan.command, /up -d/);
  assert.equal(plan.executed, false);
});

test('up refuses when COMPOSE_PROJECT_NAME points at another project', () => {
  const { status, stderr } = run(['up', '--dry-run'], { COMPOSE_PROJECT_NAME: 'flowforge' });
  assert.equal(status, 2);
  assert.match(stderr, /only operates on "parcelproof"/);
});

test('up refuses when the env file is missing', () => {
  const { status, stderr } = run(['up', '--dry-run', '--env-path', path.join(ROOT, 'no-such-file.env')]);
  assert.equal(status, 2);
  assert.match(stderr, /init-env/);
});

test('down --dry-run exits 0 and never removes volumes', () => {
  const { status, stdout } = run(['down', '--dry-run']);
  assert.equal(status, 0, stdout);
  const plan = JSON.parse(stdout);
  assert.equal(plan.project, 'parcelproof');
  assert.match(plan.command, /compose -p parcelproof/);
  assert.equal(/\s-v(\s|$)/.test(plan.command), false);
  assert.equal(plan.command.includes('--volumes'), false);
  assert.equal(plan.preservesVolumes, true);
});
