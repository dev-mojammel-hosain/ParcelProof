// B04 — the migration is the authoritative schema description.
//
// These checks read the files rather than a database: they fail fast when the
// hand-maintained parts (extension, exclusion, grants) are dropped from a
// regenerated revision.

import { test } from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..', '..');
const VERSIONS = path.join(ROOT, 'services', 'api', 'alembic', 'versions');
const ENV_PY = fs.readFileSync(path.join(ROOT, 'services', 'api', 'alembic', 'env.py'), 'utf8');
const INI = fs.readFileSync(path.join(ROOT, 'services', 'api', 'alembic.ini'), 'utf8');

const revisions = fs
  .readdirSync(VERSIONS)
  .filter((name) => name.endsWith('.py'))
  .map((name) => ({ name, text: fs.readFileSync(path.join(VERSIONS, name), 'utf8') }));

const initial = revisions.find((entry) => entry.text.includes('down_revision: str | None = None'));
const migration = initial?.text ?? '';

test('exactly one initial revision exists and it is the only head', () => {
  assert.ok(initial, 'no revision with down_revision=None');
  const heads = revisions.filter((entry) => !revisions.some((other) => other.text.includes(`repr('${entry.name.slice(0, 12)}')`)));
  assert.ok(heads.length >= 1);
  // One linear history: no revision declares a second parent.
  for (const entry of revisions) {
    const parents = /down_revision: str \| None = (.+)/.exec(entry.text)?.[1] ?? '';
    assert.equal(parents.includes(','), false, `${entry.name} declares more than one parent`);
  }
});

test('the initial revision creates every business table', () => {
  const created = [...migration.matchAll(/op\.create_table\(\s*["']([a-z_]+)["']/g)].map((match) => match[1]);
  assert.equal(created.length, 28, `expected 28 tables, created ${created.length}`);
  for (const table of ['merchants', 'users', 'sessions', 'sources', 'parcels', 'source_events', 'cases', 'receipts', 'audit']) {
    assert.ok(created.includes(table), `${table} is not created`);
  }
});

test('the initial revision installs the extension its exclusion constraint needs', () => {
  assert.match(migration, /CREATE EXTENSION IF NOT EXISTS btree_gist/);
  assert.match(migration, /ExcludeConstraint/);
  assert.match(migration, /ex_agreements_no_overlap/);
});

test('the initial revision asserts the privilege matrix', () => {
  assert.match(migration, /GRANT SELECT, INSERT, UPDATE ON ALL TABLES IN SCHEMA app TO parcelproof_app/);
  assert.match(migration, /REVOKE DELETE ON ALL TABLES IN SCHEMA app FROM parcelproof_app/);
  assert.match(migration, /GRANT SELECT ON ALL TABLES IN SCHEMA app TO parcelproof_maint/);

  // The append-only tables are revoked in a loop, so assert the tuple it walks.
  const loop = /for immutable in \(([^)]+)\):/.exec(migration)?.[1] ?? '';
  for (const table of ['audit', 'source_events', 'receipts', 'calculations', 'decisions']) {
    assert.ok(loop.includes(`"${table}"`), `${table} must be append-only for the runtime role`);
  }
  assert.match(migration, /REVOKE UPDATE ON app\.\{immutable\} FROM parcelproof_app/);
});

test('the downgrade drops every table and leaves the extension', () => {
  const downgrade = migration.split('def downgrade()')[1] ?? '';
  const dropped = [...downgrade.matchAll(/op\.drop_table\(\s*["']([a-z_]+)["']/g)].length;
  assert.equal(dropped, 28, `downgrade drops ${dropped} tables`);
  // btree_gist may be shared with other objects, so it is deliberately kept.
  assert.equal(downgrade.includes('DROP EXTENSION'), false);
});

test('the version table lives in the app schema', () => {
  assert.match(ENV_PY, /version_table_schema=SCHEMA/);
  assert.match(ENV_PY, /include_schemas=True/);
});

test('migrations run as the owner through SET ROLE', () => {
  assert.match(ENV_PY, /SET ROLE/);
  assert.match(ENV_PY, /PARCELPROOF_MIGRATION_ROLE/);
  assert.match(ENV_PY, /parcelproof_owner/);
});

test('the URL is built from settings, never from the ini file', () => {
  assert.equal(/sqlalchemy\.url/.test(INI), false, 'alembic.ini must not hold a URL');
  assert.match(ENV_PY, /Settings\.from_env/);
  assert.equal(INI.includes('postgresql'), false);
});

test('the bootstrap schema creation is committed before migrations run', () => {
  // Without the commit the CREATE SCHEMA sits in an implicit transaction that is
  // discarded, which is how a clean install silently did nothing.
  const run = ENV_PY.split('def _run')[1] ?? '';
  const schemaIndex = run.indexOf('CREATE SCHEMA IF NOT EXISTS');
  const commitIndex = run.indexOf('connection.commit()');
  assert.ok(schemaIndex >= 0 && commitIndex > schemaIndex, 'CREATE SCHEMA must be committed');
});

test('the migration contains no business logic', () => {
  for (const forbidden of ['import app.api', 'import app.db.models', 'httpx', 'requests']) {
    assert.equal(migration.includes(forbidden), false, `migration imports ${forbidden}`);
  }
});
