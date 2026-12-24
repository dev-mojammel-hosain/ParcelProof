// Simulated environment snapshots for B01 tests.
//
// The doctor core is a pure function over a snapshot so failure paths can be
// exercised without occupying a port, filling a disk or uninstalling a tool.

export const BASE_SNAPSHOT = {
  generatedAt: '2026-12-24T09:00:00.000Z',
  host: {
    platform: 'win32',
    release: '10.0.26300',
    arch: 'x64',
    osName: 'Windows 11 Home Single Language',
    osVersion: '10.0.26300',
    timezone: 'Asia/Dhaka',
    cpus: 8,
    totalMemoryMiB: 16206,
    freeMemoryMiB: 3612,
  },
  tools: [
    { name: 'node', required: true, present: true, version: '24.21.0', note: null },
    { name: 'npm', required: false, present: true, version: '11.19.0', note: null },
    { name: 'git', required: true, present: true, version: '2.54.0', note: null },
    { name: 'docker', required: true, present: true, version: '29.10.2', note: null },
    { name: 'docker compose', required: true, present: true, version: 'v5.8.1', note: null },
    { name: 'wsl', required: false, present: true, version: null, note: 'distro docker-desktop' },
  ],
  ports: [
    { port: 8443, purpose: 'desk gateway (loopback)', available: true },
    { port: 5678, purpose: 'n8n editor (loopback)', available: true },
    { port: 5432, purpose: 'PostgreSQL', available: true },
  ],
  storage: {
    drive: 'C:',
    freeGiB: 17.47,
    failBelowGiB: 10,
    readinessTargetGiB: 20,
    probed: true,
    error: null,
  },
  docker: {
    present: true,
    daemonReachable: true,
    serverVersion: '29.10.2',
    containers: [
      { name: 'supabase_db_FlowForge', image: 'postgres:17.12', state: 'running', project: 'flowforge' },
    ],
    foreignCount: 1,
    error: null,
  },
  wsl: { present: true, distro: 'docker-desktop' },
  env: {
    filePresent: false,
    secrets: [
      { name: 'PARCELPROOF_APP_PASSWORD', present: false, source: 'none' },
      { name: 'N8N_ENCRYPTION_KEY', present: false, source: 'none' },
    ],
  },
};

function isPlainObject(value) {
  return value !== null && typeof value === 'object' && !Array.isArray(value);
}

function merge(base, patch) {
  if (patch === undefined) return base;
  if (!isPlainObject(base) || !isPlainObject(patch)) return patch;
  const out = { ...base };
  for (const [key, value] of Object.entries(patch)) {
    out[key] = isPlainObject(value) && isPlainObject(base[key]) ? merge(base[key], value) : value;
  }
  return out;
}

/** Build a snapshot by deep-merging `overrides` onto the healthy baseline. */
export function makeSnapshot(overrides = {}) {
  return merge(BASE_SNAPSHOT, overrides);
}

/** Replace one tool entry in a snapshot copy. */
export function withTool(snapshot, name, patch) {
  return {
    ...snapshot,
    tools: snapshot.tools.map((tool) => (tool.name === name ? { ...tool, ...patch } : tool)),
  };
}

/** Replace one port entry in a snapshot copy. */
export function withPort(snapshot, port, patch) {
  return {
    ...snapshot,
    ports: snapshot.ports.map((entry) => (entry.port === port ? { ...entry, ...patch } : entry)),
  };
}

export function checksWithStatus(report, status) {
  return report.checks.filter((check) => check.status === status);
}
