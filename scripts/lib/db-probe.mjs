// Read-only live database probe for `doctor --db`.
// Runs inside the ParcelProof container; nothing is written.

import { spawnSync } from 'node:child_process';

export const DB_CONTAINER = 'parcelproof-db';

const EXPECTED_DATABASES = { parcelproof: 'parcelproof_owner', n8n: 'n8n_owner' };
const EXPECTED_ROLES = [
  'parcelproof_owner',
  'parcelproof_migrator',
  'parcelproof_app',
  'parcelproof_maint',
  'n8n_owner',
];

function docker(args, { input, timeout = 20000 } = {}) {
  const result = spawnSync('docker', args, { encoding: 'utf8', timeout, input });
  return {
    status: result.status,
    stdout: (result.stdout ?? '').trim(),
    stderr: (result.stderr ?? '').trim(),
  };
}

function psql(statement, database = 'postgres') {
  return docker([
    'exec',
    DB_CONTAINER,
    'psql',
    '-U',
    'postgres',
    '-d',
    database,
    '-v',
    'ON_ERROR_STOP=1',
    '-tAc',
    statement,
  ]);
}

export function probeDatabase() {
  const state = docker(['inspect', DB_CONTAINER, '--format', '{{.State.Status}}|{{if .State.Health}}{{.State.Health.Status}}{{end}}']);
  if (state.status !== 0) {
    return {
      container: DB_CONTAINER,
      state: 'missing',
      health: null,
      databases: [],
      roles: [],
      schemaApp: false,
      error: state.stderr || 'container not found',
    };
  }
  const [containerState, health] = state.stdout.split('|');

  const databases = psql(
    "SELECT datname || ':' || pg_get_userbyid(datdba) FROM pg_database " +
      "WHERE datname IN ('parcelproof','n8n') ORDER BY datname",
  );
  const roles = psql(
    "SELECT rolname || ':' || rolsuper || ':' || rolcreatedb || ':' || rolcreaterole || ':' || rolcanlogin " +
      `FROM pg_roles WHERE rolname IN (${EXPECTED_ROLES.map((r) => `'${r}'`).join(',')}) ORDER BY rolname`,
  );
  const schema = psql(
    "SELECT pg_get_userbyid(nspowner) FROM pg_namespace WHERE nspname = 'app'",
    'parcelproof',
  );

  const error = [databases, roles, schema].find((r) => r.status !== 0)?.stderr ?? null;

  return {
    container: DB_CONTAINER,
    state: containerState,
    health: health || null,
    databases: databases.stdout
      .split(/\r?\n/)
      .filter(Boolean)
      .map((row) => {
        const [name, owner] = row.split(':');
        return { name, owner };
      }),
    roles: roles.stdout
      .split(/\r?\n/)
      .filter(Boolean)
      .map((row) => {
        const [name, superuser, createdb, createrole, login] = row.split(':');
        return {
          name,
          superuser: superuser === 'true',
          createdb: createdb === 'true',
          createrole: createrole === 'true',
          login: login === 'true',
        };
      }),
    schemaApp: schema.status === 0 && schema.stdout.length > 0,
    schemaAppOwner: schema.status === 0 ? schema.stdout : null,
    error,
  };
}

export const EXPECTED = { databases: EXPECTED_DATABASES, roles: EXPECTED_ROLES };
