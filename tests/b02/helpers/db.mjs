// Helpers for B02 live-database tests. All SQL runs inside the ParcelProof
// container; no host PostgreSQL client is required and no password is ever
// placed on a command line (it travels on stdin for TCP authentication tests).

import { spawnSync } from 'node:child_process';

export const CONTAINER = 'parcelproof-db';

export function docker(args, { input, timeout = 40000 } = {}) {
  const result = spawnSync('docker', args, { encoding: 'utf8', timeout, input });
  return {
    status: result.status,
    stdout: (result.stdout ?? '').trim(),
    stderr: (result.stderr ?? '').trim(),
  };
}

/** Run SQL as the bootstrap superuser over the container's local socket. */
export function sql(db, statement, { as = 'postgres' } = {}) {
  return docker([
    'exec',
    CONTAINER,
    'psql',
    '-U',
    as,
    '-d',
    db,
    '-v',
    'ON_ERROR_STOP=1',
    '-tAc',
    statement,
  ]);
}

/** Run an init script file from the container's mounted directory. */
export function sqlFile(db, containerPath) {
  return docker(['exec', CONTAINER, 'psql', '-U', 'postgres', '-d', db, '-v', 'ON_ERROR_STOP=1', '-f', containerPath]);
}

/**
 * The container's own address. pg_hba trusts loopback, so connecting over the
 * container IP is what actually exercises scram-sha-256 password authentication.
 */
export function containerIp() {
  const result = docker([
    'inspect',
    CONTAINER,
    '--format',
    '{{range .NetworkSettings.Networks}}{{.IPAddress}}{{end}}',
  ]);
  return result.stdout;
}

/**
 * Connect as a role over TCP so password authentication is exercised.
 * The password is read from stdin by the shell inside the container; it never
 * appears on a command line.
 */
export function sqlAsTcp(role, db, statement, password, host = containerIp()) {
  const script =
    'IFS= read -r PGPASSWORD; export PGPASSWORD; ' +
    'exec psql -h "$0" -U "$1" -d "$2" -v ON_ERROR_STOP=1 -tAc "$3"';
  return docker(['exec', '-i', CONTAINER, 'sh', '-c', script, host, role, db, statement], {
    input: `${password}\n`,
  });
}

export function containerHealth() {
  const result = docker(['inspect', CONTAINER, '--format', '{{.State.Status}} {{if .State.Health}}{{.State.Health.Status}}{{end}}']);
  return { status: result.status, text: result.stdout };
}

export function waitForHealthy({ timeoutMs = 90000, intervalMs = 2000 } = {}) {
  const deadline = Date.now() + timeoutMs;
  let last = '';
  while (Date.now() < deadline) {
    const health = containerHealth();
    last = health.text;
    if (health.status === 0 && last.startsWith('running healthy')) return true;
    Atomics.wait(new Int32Array(new SharedArrayBuffer(4)), 0, 0, intervalMs);
  }
  throw new Error(`container did not become healthy (last: "${last}")`);
}
