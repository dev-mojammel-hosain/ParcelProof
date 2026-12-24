// B04 — clean install, reproducibility, downgrade and readiness on an empty
// database. Every database used here is disposable, explicitly named and
// dropped again; the real `parcelproof` database is never reset.

import { test, before, after } from 'node:test';
import assert from 'node:assert/strict';
import { spawnSync } from 'node:child_process';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..', '..');
const DB_CONTAINER = 'parcelproof-db';
const COMPOSE = [
  'compose',
  '-p',
  'parcelproof',
  '-f',
  path.join(ROOT, 'infra', 'compose', 'compose.yaml'),
  '--env-file',
  path.join(ROOT, '.env'),
];

const CLEAN_DB = 'parcelproof_b04_clean';
const EMPTY_DB = 'parcelproof_b04_empty';

function psql(database, statement) {
  return spawnSync('docker', ['exec', DB_CONTAINER, 'psql', '-U', 'postgres', '-d', database, '-tAc', statement], {
    encoding: 'utf8',
    timeout: 60000,
  });
}

function scalar(database, statement) {
  const result = psql(database, statement);
  assert.equal(result.status, 0, result.stderr);
  return (result.stdout ?? '').trim();
}

function migrate(database, ...args) {
  return spawnSync(
    process.execPath,
    [path.join(ROOT, 'scripts', 'task.mjs'), 'migrate', '--db', database, ...args],
    { cwd: ROOT, encoding: 'utf8', timeout: 300000 },
  );
}

function dropDatabase(name) {
  psql('postgres', `DROP DATABASE IF EXISTS ${name} WITH (FORCE)`);
}

function createDatabase(name) {
  dropDatabase(name);
  const result = psql(
    'postgres',
    `CREATE DATABASE ${name} OWNER parcelproof_owner ENCODING 'UTF8' TEMPLATE template0`,
  );
  assert.equal(result.status, 0, result.stderr);
}

before(() => {
  createDatabase(CLEAN_DB);
  createDatabase(EMPTY_DB);
});

after(() => {
  dropDatabase(CLEAN_DB);
  dropDatabase(EMPTY_DB);
});

test('a clean database migrates from nothing to head', () => {
  assert.equal(scalar(CLEAN_DB, "SELECT count(*) FROM pg_tables WHERE schemaname = 'app'"), '0');

  const result = migrate(CLEAN_DB, '--no-expect');
  assert.equal(result.status, 0, `${result.stdout}\n${result.stderr}`);

  assert.equal(scalar(CLEAN_DB, "SELECT count(*) FROM pg_tables WHERE schemaname = 'app'"), '29');
  assert.match(scalar(CLEAN_DB, 'SELECT version_num FROM app.alembic_version'), /^[0-9a-z]+$/);
});

test('the migration is repeatable: a second run changes nothing', () => {
  const revision = scalar(CLEAN_DB, 'SELECT version_num FROM app.alembic_version');
  const tables = scalar(CLEAN_DB, "SELECT count(*) FROM pg_tables WHERE schemaname = 'app'");

  const result = migrate(CLEAN_DB, '--no-expect');
  assert.equal(result.status, 0, `${result.stdout}\n${result.stderr}`);

  assert.equal(scalar(CLEAN_DB, 'SELECT version_num FROM app.alembic_version'), revision);
  assert.equal(scalar(CLEAN_DB, "SELECT count(*) FROM pg_tables WHERE schemaname = 'app'"), tables);
});

test('the clean install has the same constraint inventory as the real database', () => {
  const counts = (database) =>
    scalar(
      database,
      "SELECT (SELECT count(*) FROM pg_constraint c JOIN pg_namespace n ON n.oid = c.connamespace " +
        "WHERE n.nspname = 'app' AND c.contype = 'f') || '/' || " +
        "(SELECT count(*) FROM pg_constraint c JOIN pg_namespace n ON n.oid = c.connamespace " +
        "WHERE n.nspname = 'app' AND c.contype = 'c') || '/' || " +
        "(SELECT count(*) FROM pg_constraint c JOIN pg_namespace n ON n.oid = c.connamespace " +
        "WHERE n.nspname = 'app' AND c.contype = 'x')",
    );

  assert.equal(counts(CLEAN_DB), counts('parcelproof'));
});

test('readiness reports 503 with an unenforced schema on an unmigrated database', () => {
  const revision = scalar(CLEAN_DB, 'SELECT version_num FROM app.alembic_version');
  // A throwaway app process pointed at the empty database with the expectation
  // set: the schema probe must fail while the database probe still passes.
  const script = [
    'from fastapi.testclient import TestClient',
    'from app.main import create_app',
    'from app.config import Settings',
    'import os',
    'c = TestClient(create_app(Settings.from_env(os.environ)))',
    'c.__enter__()',
    'r = c.get("/health/ready")',
    'print(r.status_code)',
    'print(r.text)',
    'c.__exit__(None, None, None)',
  ].join('; ');

  const result = spawnSync(
    'docker',
    [
      ...COMPOSE,
      'run',
      '--rm',
      '--no-deps',
      '-e',
      `PARCELPROOF_DB_NAME=${EMPTY_DB}`,
      '-e',
      `PARCELPROOF_EXPECTED_SCHEMA_REVISION=${revision}`,
      'api-test',
      'python',
      '-c',
      script,
    ],
    { cwd: ROOT, encoding: 'utf8', timeout: 180000 },
  );

  const output = `${result.stdout ?? ''}${result.stderr ?? ''}`;
  assert.match(output, /^503$/m, output);
  assert.match(output, /SCHEMA_REVISION_MISMATCH/, output);
  assert.match(output, /"database":\{"status":"ok"/, output);
});

test('the downgrade removes every business table and the database still migrates', () => {
  const down = spawnSync(
    'docker',
    [
      ...COMPOSE,
      'run',
      '--rm',
      '--no-deps',
      '-e',
      `PARCELPROOF_DB_NAME=${CLEAN_DB}`,
      'api-migrate',
      'python',
      '-m',
      'alembic',
      'downgrade',
      'base',
    ],
    { cwd: ROOT, encoding: 'utf8', timeout: 180000 },
  );
  assert.equal(down.status, 0, `${down.stdout}\n${down.stderr}`);

  const businessTables = scalar(
    CLEAN_DB,
    "SELECT count(*) FROM pg_tables WHERE schemaname = 'app' AND tablename <> 'alembic_version'",
  );
  assert.equal(businessTables, '0');

  // Re-upgrading proves the downgrade left a consistent state.
  const again = migrate(CLEAN_DB, '--no-expect');
  assert.equal(again.status, 0, `${again.stdout}\n${again.stderr}`);
  assert.equal(scalar(CLEAN_DB, "SELECT count(*) FROM pg_tables WHERE schemaname = 'app'"), '29');
});

test('the real database is at head and consistent with the code', () => {
  const result = spawnSync(process.execPath, [path.join(ROOT, 'scripts', 'task.mjs'), 'migrate', '--check'], {
    cwd: ROOT,
    encoding: 'utf8',
    timeout: 180000,
  });

  assert.equal(result.status, 0, `${result.stdout}\n${result.stderr}`);
  assert.match(result.stdout, /\[pass\] revision consistency/);
  assert.match(result.stdout, /applied=\w+ expected=\w+/);
});

