// B02 — live database acceptance checks against the running sandbox stack.
// Every negative test asserts a *permission* error on an object that exists.

import { test, before, after } from 'node:test';
import assert from 'node:assert/strict';
import { fileURLToPath } from 'node:url';
import path from 'node:path';
import { readEnvFile } from '../../scripts/lib/env-file.mjs';
import { CONTAINER, docker, sql, sqlAsTcp, sqlFile, waitForHealthy } from './helpers/db.mjs';

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..', '..');
const env = readEnvFile(path.join(ROOT, '.env')) ?? new Map();

const ROLES = {
  parcelproof_owner: { db: 'parcelproof', password: 'PARCELPROOF_OWNER_PASSWORD' },
  parcelproof_migrator: { db: 'parcelproof', password: 'PARCELPROOF_MIGRATOR_PASSWORD' },
  parcelproof_app: { db: 'parcelproof', password: 'PARCELPROOF_APP_PASSWORD' },
  parcelproof_maint: { db: 'parcelproof', password: 'PARCELPROOF_MAINT_PASSWORD' },
  n8n_owner: { db: 'n8n', password: 'N8N_DB_PASSWORD' },
};

const password = (role) => env.get(ROLES[role].password);

before(() => {
  assert.ok(env.size > 0, 'run `npm run init-env` before the live tests');
  assert.equal(containerHealthOk(), true, 'the parcelproof stack is not running — run `npm run up`');
});

function containerHealthOk() {
  const result = docker(['inspect', CONTAINER, '--format', '{{.State.Status}} {{if .State.Health}}{{.State.Health.Status}}{{end}}']);
  return result.status === 0 && result.stdout.startsWith('running healthy');
}

test('live: the database container is running and healthy', () => {
  waitForHealthy();
  const result = docker(['inspect', CONTAINER, '--format', '{{.State.Status}} {{.State.Health.Status}}']);
  assert.equal(result.stdout, 'running healthy');
});

test('live: five identities exist and none is privileged', () => {
  const result = sql(
    'postgres',
    `SELECT rolname || ':' || rolsuper || ':' || rolcreatedb || ':' || rolcreaterole || ':' || rolcanlogin
     FROM pg_roles WHERE rolname IN (${Object.keys(ROLES).map((r) => `'${r}'`).join(',')}) ORDER BY rolname`,
  );
  assert.equal(result.status, 0, result.stderr);
  const rows = result.stdout.split(/\r?\n/).filter(Boolean);
  assert.equal(rows.length, 5, `expected 5 roles, saw: ${rows.join(' | ')}`);
  for (const row of rows) {
    const [name, isSuper, canCreateDb, canCreateRole, canLogin] = row.split(':');
    assert.equal(isSuper, 'false', `${name} must not be superuser`);
    assert.equal(canCreateDb, 'false', `${name} must not create databases`);
    assert.equal(canCreateRole, 'false', `${name} must not create roles`);
    assert.equal(canLogin, 'true', `${name} must be able to log in`);
  }
});

test('live: parcelproof and n8n exist with distinct owners', () => {
  const result = sql(
    'postgres',
    "SELECT datname || ':' || pg_get_userbyid(datdba) FROM pg_database WHERE datname IN ('parcelproof','n8n') ORDER BY datname",
  );
  assert.equal(result.status, 0, result.stderr);
  assert.deepEqual(result.stdout.split(/\r?\n/).filter(Boolean), [
    'n8n:n8n_owner',
    'parcelproof:parcelproof_owner',
  ]);
});

test('live: each identity authenticates over TCP with its generated password', () => {
  for (const [role, spec] of Object.entries(ROLES)) {
    const result = sqlAsTcp(role, spec.db, 'SELECT current_user', password(role));
    assert.equal(result.status, 0, `${role}: ${result.stderr}`);
    assert.equal(result.stdout, role, `${role} connected as the wrong user`);
  }
});

test('live: a wrong password is rejected', () => {
  const result = sqlAsTcp('parcelproof_app', 'parcelproof', 'SELECT 1', 'definitely-not-the-password');
  assert.notEqual(result.status, 0);
  assert.match(result.stderr, /password authentication failed/);
});

test('live: isolation — n8n_owner cannot connect to the parcelproof database', () => {
  const result = sqlAsTcp('n8n_owner', 'parcelproof', 'SELECT 1', password('n8n_owner'));
  assert.notEqual(result.status, 0);
  assert.match(result.stderr, /permission denied for database/);
});

test('live: isolation — parcelproof_app cannot connect to the n8n database', () => {
  const result = sqlAsTcp('parcelproof_app', 'n8n', 'SELECT 1', password('parcelproof_app'));
  assert.notEqual(result.status, 0);
  assert.match(result.stderr, /permission denied for database/);
});

test('live: isolation — parcelproof_owner cannot connect to the n8n database', () => {
  const result = sqlAsTcp('parcelproof_owner', 'n8n', 'SELECT 1', password('parcelproof_owner'));
  assert.notEqual(result.status, 0);
  assert.match(result.stderr, /permission denied for database/);
});

test('live: parcelproof_app cannot create a table', () => {
  const result = sqlAsTcp(
    'parcelproof_app',
    'parcelproof',
    'CREATE TABLE app.b02_should_fail (id int)',
    password('parcelproof_app'),
  );
  assert.notEqual(result.status, 0);
  assert.match(result.stderr, /permission denied for schema app/);
});

test('live: parcelproof_migrator cannot create a table without acting as the owner', () => {
  const result = sqlAsTcp(
    'parcelproof_migrator',
    'parcelproof',
    'CREATE TABLE app.b02_should_fail_2 (id int)',
    password('parcelproof_migrator'),
  );
  assert.notEqual(result.status, 0);
  assert.match(result.stderr, /permission denied for schema app/);
});

// The real `audit` table arrives in B04. Until then a representative table is
// created in the real `app` schema by the real migration identity, so the
// default-privilege mechanism is exercised exactly as it will be later.
test('live: the migrator may act as the owner but does not inherit owner privileges', () => {
  const membership = sql(
    'postgres',
    "SELECT m.inherit_option::text || ':' || m.set_option::text FROM pg_auth_members m " +
      "JOIN pg_roles r ON r.oid = m.roleid JOIN pg_roles u ON u.oid = m.member " +
      "WHERE u.rolname = 'parcelproof_migrator' AND r.rolname = 'parcelproof_owner'",
  );
  assert.equal(membership.status, 0, membership.stderr);
  assert.equal(membership.stdout, 'false:true', 'membership must be SET without INHERIT');
});

test('live: a representative audit table created through the migrator is owned by parcelproof_owner', () => {
  const create = sql(
    'parcelproof',
    'SET ROLE parcelproof_migrator; SET ROLE parcelproof_owner; ' +
      'CREATE TABLE IF NOT EXISTS app.b02_probe_audit (id bigserial PRIMARY KEY, note text); RESET ROLE;',
  );
  assert.equal(create.status, 0, create.stderr);

  const owner = sql('parcelproof', "SELECT pg_get_userbyid(relowner) FROM pg_class WHERE oid = 'app.b02_probe_audit'::regclass");
  assert.equal(owner.stdout, 'parcelproof_owner');
});

test('live: parcelproof_app can SELECT, INSERT and UPDATE the audit fixture (positive)', () => {
  const insert = sqlAsTcp(
    'parcelproof_app',
    'parcelproof',
    "INSERT INTO app.b02_probe_audit (note) VALUES ('b02-positive') RETURNING id",
    password('parcelproof_app'),
  );
  assert.equal(insert.status, 0, insert.stderr);
  // psql prints the RETURNING row and then the command tag.
  const id = Number(insert.stdout.split(/\r?\n/)[0]);
  assert.ok(Number.isInteger(id) && id > 0, `unexpected id: ${insert.stdout}`);

  const update = sqlAsTcp(
    'parcelproof_app',
    'parcelproof',
    `UPDATE app.b02_probe_audit SET note = 'b02-updated' WHERE id = ${id}`,
    password('parcelproof_app'),
  );
  assert.equal(update.status, 0, update.stderr);

  const select = sqlAsTcp(
    'parcelproof_app',
    'parcelproof',
    `SELECT note FROM app.b02_probe_audit WHERE id = ${id}`,
    password('parcelproof_app'),
  );
  assert.equal(select.status, 0, select.stderr);
  assert.equal(select.stdout, 'b02-updated');
});

test('live: parcelproof_app cannot DELETE from the audit fixture (negative, table exists)', () => {
  // Prove the table exists and is visible to the role first, so a
  // "relation does not exist" error can never be mistaken for a denial.
  const visible = sqlAsTcp(
    'parcelproof_app',
    'parcelproof',
    'SELECT count(*) FROM app.b02_probe_audit',
    password('parcelproof_app'),
  );
  assert.equal(visible.status, 0, visible.stderr);
  assert.ok(Number(visible.stdout) >= 1, 'fixture table must contain a row before the denial test');

  const denied = sqlAsTcp(
    'parcelproof_app',
    'parcelproof',
    'DELETE FROM app.b02_probe_audit',
    password('parcelproof_app'),
  );
  assert.notEqual(denied.status, 0);
  assert.match(denied.stderr, /permission denied for table b02_probe_audit/);
});

test('live: parcelproof_app cannot ALTER or DROP the audit fixture (negative)', () => {
  const alter = sqlAsTcp(
    'parcelproof_app',
    'parcelproof',
    'ALTER TABLE app.b02_probe_audit ADD COLUMN tampered text',
    password('parcelproof_app'),
  );
  assert.notEqual(alter.status, 0);
  assert.match(alter.stderr, /must be owner of table b02_probe_audit/);

  const drop = sqlAsTcp(
    'parcelproof_app',
    'parcelproof',
    'DROP TABLE app.b02_probe_audit',
    password('parcelproof_app'),
  );
  assert.notEqual(drop.status, 0);
  assert.match(drop.stderr, /must be owner of table b02_probe_audit/);
});

test('live: parcelproof_maint can read the fixture but not delete from it', () => {
  const select = sqlAsTcp(
    'parcelproof_maint',
    'parcelproof',
    'SELECT count(*) FROM app.b02_probe_audit',
    password('parcelproof_maint'),
  );
  assert.equal(select.status, 0, select.stderr);

  const denied = sqlAsTcp(
    'parcelproof_maint',
    'parcelproof',
    'DELETE FROM app.b02_probe_audit',
    password('parcelproof_maint'),
  );
  assert.notEqual(denied.status, 0);
  assert.match(denied.stderr, /permission denied for table b02_probe_audit/);
});

test('live: re-running the init scripts is idempotent', () => {
  const snapshot = () =>
    sql(
      'postgres',
      "SELECT string_agg(rolname || ':' || rolsuper || ':' || rolcreatedb, ',' ORDER BY rolname) " +
        "FROM pg_roles WHERE rolname IN ('parcelproof_owner','parcelproof_migrator','parcelproof_app','parcelproof_maint','n8n_owner')",
    ).stdout;

  const before = snapshot();
  assert.equal(before.split(',').length, 5);

  const roles = sqlFile('postgres', '/docker-entrypoint-initdb.d/01-roles.sql');
  assert.equal(roles.status, 0, roles.stderr);
  const databases = sqlFile('postgres', '/docker-entrypoint-initdb.d/02-databases.sql');
  assert.equal(databases.status, 0, databases.stderr);

  assert.equal(snapshot(), before, 'role state must not drift after a re-run');

  const owners = sql(
    'postgres',
    "SELECT string_agg(datname || ':' || pg_get_userbyid(datdba), ',' ORDER BY datname) FROM pg_database WHERE datname IN ('parcelproof','n8n')",
  );
  assert.equal(owners.stdout, 'n8n:n8n_owner,parcelproof:parcelproof_owner');
});

test('live: restarting the container preserves roles, databases and data', () => {
  const before = sql('parcelproof', 'SELECT count(*) FROM app.b02_probe_audit');
  assert.equal(before.status, 0, before.stderr);
  const rowsBefore = Number(before.stdout);
  assert.ok(rowsBefore >= 1, 'fixture must hold at least one row before the restart');

  const restart = docker(['restart', CONTAINER], { timeout: 120000 });
  assert.equal(restart.status, 0, restart.stderr);
  waitForHealthy();

  const after = sql('parcelproof', 'SELECT count(*) FROM app.b02_probe_audit');
  assert.equal(after.status, 0, after.stderr);
  assert.equal(Number(after.stdout), rowsBefore, 'rows must survive a restart');

  const roles = sql(
    'postgres',
    "SELECT count(*) FROM pg_roles WHERE rolname IN ('parcelproof_owner','parcelproof_migrator','parcelproof_app','parcelproof_maint','n8n_owner')",
  );
  assert.equal(Number(roles.stdout), 5, 'roles must survive a restart');
});

test('live: data is on the parcelproof_pgdata named volume and no host port is published', () => {
  const mounts = JSON.parse(docker(['inspect', CONTAINER, '--format', '{{json .Mounts}}']).stdout);
  const volume = mounts.find((mount) => mount.Type === 'volume' && mount.Name === 'parcelproof_pgdata');
  assert.ok(volume, 'parcelproof_pgdata volume mount is missing');
  assert.equal(volume.Destination, '/var/lib/postgresql');

  const ports = docker(['inspect', CONTAINER, '--format', '{{json .NetworkSettings.Ports}}']).stdout;
  const bindings = JSON.parse(ports ?? '{}') ?? {};
  const published = Object.entries(bindings).filter(
    ([, hostBindings]) => Array.isArray(hostBindings) && hostBindings.length > 0,
  );
  assert.deepEqual(published, [], `expected no host port bindings, got ${ports}`);
});

test('live: the database is only on the internal network', () => {
  const networks = docker([
    'inspect',
    CONTAINER,
    '--format',
    '{{range $k, $v := .NetworkSettings.Networks}}{{$k}} {{end}}',
  ]).stdout;
  assert.match(networks, /parcelproof_internal/);
  assert.equal(networks.includes('parcelproof_edge'), false, 'db must not join the edge network');

  const internal = docker(['network', 'inspect', 'parcelproof_internal', '--format', '{{.Internal}}']).stdout;
  assert.equal(internal, 'true');
});

after(() => {
  sql('parcelproof', 'DROP TABLE IF EXISTS app.b02_probe_audit');
});


