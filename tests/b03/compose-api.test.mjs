// B03 — the API is wired into the project-scoped Compose topology only.

import { test } from 'node:test';
import assert from 'node:assert/strict';
import { spawnSync } from 'node:child_process';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..', '..');

function composeConfig(...extra) {
  const result = spawnSync(
    'docker',
    [
      'compose',
      '-p',
      'parcelproof',
      '-f',
      path.join(ROOT, 'infra', 'compose', 'compose.yaml'),
      '--env-file',
      path.join(ROOT, '.env'),
      ...extra,
      'config',
      '--format',
      'json',
    ],
    { cwd: ROOT, encoding: 'utf8', timeout: 120000 },
  );
  assert.equal(result.status, 0, result.stderr);
  return JSON.parse(result.stdout);
}

const base = composeConfig();
const withTestProfile = composeConfig('--profile', 'test');

test('the project declares exactly the api and db services by default', () => {
  assert.deepEqual(Object.keys(base.services).sort(), ['api', 'db']);
});

test('the api runs the locally built image', () => {
  assert.equal(base.services.api.image, 'parcelproof-api:local');
  assert.equal(base.services.api.container_name, 'parcelproof-api');
});

test('the api publishes no host port', () => {
  const published = base.services.api.ports ?? [];
  assert.deepEqual(published, [], 'the API must not be reachable from the host');
  assert.deepEqual(base.services.api.expose, ['8000']);
});

test('the api sits on the internal network only', () => {
  assert.deepEqual(Object.keys(base.services.api.networks), ['internal']);
  assert.equal(base.networks.internal.internal, true);
  assert.equal(base.networks.internal.name, 'parcelproof_internal');
});

test('the api waits for a healthy database', () => {
  assert.equal(base.services.api.depends_on.db.condition, 'service_healthy');
});

test('the api is health-checked and hardened', () => {
  assert.ok(base.services.api.healthcheck, 'no healthcheck declared');
  assert.deepEqual(base.services.api.cap_drop, ['ALL']);
  assert.ok(base.services.api.security_opt.includes('no-new-privileges:true'));
  assert.equal(Number(base.services.api.mem_limit), 536870912);
});

test('the api receives its configuration from the environment, never the file', () => {
  const environment = base.services.api.environment;
  for (const key of [
    'PARCELPROOF_APP_PASSWORD',
    'API_SESSION_SECRET',
    'API_CSRF_SECRET',
    'POSTGRES_HOST',
    'POSTGRES_PORT',
  ]) {
    assert.ok(Object.hasOwn(environment, key), `${key} is not passed to the container`);
  }
  const serialised = JSON.stringify(environment);
  assert.equal(/postgresql:\/\//.test(serialised), false, 'no DSN may be baked into the topology');
});

test('the test runner is opt-in behind the test profile', () => {
  assert.equal(base.services['api-test'], undefined);
  const service = withTestProfile.services['api-test'];
  assert.ok(service, 'api-test is missing from the test profile');
  assert.deepEqual(service.profiles, ['test']);
  assert.equal(service.image, 'parcelproof-api:test');
  assert.equal(service.working_dir, '/app');
});

test('the test runner mounts the source and contracts read-only', () => {
  const targets = withTestProfile.services['api-test'].volumes.map((volume) => ({
    target: volume.target,
    readonly: volume.read_only === true,
  }));

  assert.deepEqual(
    targets.sort((a, b) => a.target.localeCompare(b.target)),
    [
      { target: '/app', readonly: true },
      { target: '/contracts', readonly: true },
    ],
  );
});
