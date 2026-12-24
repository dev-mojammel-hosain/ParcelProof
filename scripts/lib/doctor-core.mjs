// Doctor core: a pure function over an environment snapshot, plus renderers.
// Kept free of I/O so failure paths are testable with simulated snapshots.

import { evaluateStoragePolicy } from './storage-policy.mjs';

export const REPORT_SCHEMA_VERSION = 2;
export const BATCH = 'B01';

const STATUS = { PASS: 'pass', WARN: 'warn', FAIL: 'fail', INFO: 'info' };

function makeCheck(id, status, message) {
  return { id, status, message };
}

function evaluateTools(tools, checks) {
  for (const tool of tools) {
    const id = `tool:${tool.name}`;
    if (tool.present) {
      checks.push(makeCheck(id, STATUS.PASS, `${tool.name} ${tool.version ?? 'present'}`));
    } else if (tool.required) {
      checks.push(makeCheck(id, STATUS.FAIL, `required tool "${tool.name}" not found`));
    } else {
      checks.push(makeCheck(id, STATUS.WARN, `advisory tool "${tool.name}" not found`));
    }
  }
}

function evaluatePorts(ports, checks) {
  for (const entry of ports) {
    const id = `port:${entry.port}`;
    if (entry.available) {
      checks.push(makeCheck(id, STATUS.PASS, `port ${entry.port} (${entry.purpose}) is free`));
    } else {
      checks.push(makeCheck(id, STATUS.FAIL, `port ${entry.port} (${entry.purpose}) is in use`));
    }
  }
}

function evaluateStorage(storage, checks) {
  const { drive, freeGiB, failBelowGiB, readinessTargetGiB, probed } = storage;
  let status;
  let message;

  if (!probed || typeof freeGiB !== 'number') {
    status = STATUS.FAIL;
    message = `free space on ${drive} could not be measured (${storage.error ?? 'unknown error'})`;
  } else if (freeGiB < failBelowGiB) {
    status = STATUS.FAIL;
    message = `${drive} has ${freeGiB} GiB free, below the ${failBelowGiB} GiB B01 failure threshold`;
  } else if (freeGiB < readinessTargetGiB) {
    status = STATUS.WARN;
    message =
      `${drive} has ${freeGiB} GiB free, below the ${readinessTargetGiB} GiB readiness target for B02 and B07 ` +
      `(the B01 failure threshold is ${failBelowGiB} GiB)`;
  } else {
    status = STATUS.PASS;
    message = `${drive} has ${freeGiB} GiB free`;
  }

  checks.push(makeCheck('storage', status, message));
  return status;
}

function evaluateDocker(docker, checks) {
  if (!docker.present) {
    // Reported by the tool check; nothing further to say about the daemon.
    return;
  }
  if (docker.daemonReachable) {
    checks.push(
      makeCheck(
        'docker-daemon',
        STATUS.PASS,
        `daemon ${docker.serverVersion ?? 'unknown'}; ${docker.containers.length} container(s), ` +
          `${docker.foreignCount} outside the parcelproof project`,
      ),
    );
  } else {
    checks.push(makeCheck('docker-daemon', STATUS.FAIL, `Docker daemon is not reachable: ${docker.error ?? 'unknown'}`));
  }
}

function evaluateEnv(env, checks) {
  const total = env.secrets.length;
  const present = env.secrets.filter((secret) => secret.present).length;
  if (!env.filePresent && present === 0) {
    checks.push(
      makeCheck('env', STATUS.WARN, `no .env file; 0 of ${total} secrets set (needed from B02)`),
    );
  } else if (present < total) {
    checks.push(
      makeCheck(
        'env',
        STATUS.INFO,
        `${present} of ${total} secrets set; .env ${env.filePresent ? 'present' : 'absent'}`,
      ),
    );
  } else {
    checks.push(makeCheck('env', STATUS.PASS, `all ${total} secrets set`));
  }
}

function evaluateDatabase(database, checks) {
  const healthy = database.state === 'running' && database.health === 'healthy';
  checks.push(
    makeCheck(
      'db:container',
      healthy ? STATUS.PASS : STATUS.FAIL,
      healthy
        ? `${database.container} is running and healthy`
        : `${database.container} state=${database.state} health=${database.health ?? 'none'}`,
    ),
  );

  const expected = ['n8n:n8n_owner', 'parcelproof:parcelproof_owner'];
  const actual = database.databases.map((entry) => `${entry.name}:${entry.owner}`);
  const databasesOk = expected.every((entry) => actual.includes(entry));
  checks.push(
    makeCheck(
      'db:databases',
      databasesOk ? STATUS.PASS : STATUS.FAIL,
      databasesOk
        ? `databases ${actual.join(', ')}`
        : `expected ${expected.join(', ')}; saw ${actual.join(', ') || 'none'}`,
    ),
  );

  const privileged = database.roles.filter((role) => role.superuser || role.createdb || role.createrole);
  const rolesOk = database.roles.length === 5 && privileged.length === 0;
  checks.push(
    makeCheck(
      'db:roles',
      rolesOk ? STATUS.PASS : STATUS.FAIL,
      rolesOk
        ? '5 least-privilege identities, none privileged'
        : `roles=${database.roles.length}, privileged=${privileged.map((r) => r.name).join(',') || 'none'}`,
    ),
  );

  const schemaOk = database.schemaApp === true && database.schemaAppOwner === 'parcelproof_owner';
  checks.push(
    makeCheck(
      'db:schema',
      schemaOk ? STATUS.PASS : STATUS.FAIL,
      schemaOk
        ? 'schema app owned by parcelproof_owner'
        : `schema app present=${database.schemaApp} owner=${database.schemaAppOwner ?? 'none'}`,
    ),
  );
}

/**
 * Evaluate a snapshot. Returns the ordered report and the process exit code
 * (1 when any check fails, otherwise 0).
 */
export function evaluateDoctor(snapshot) {
  const checks = [];

  evaluateTools(snapshot.tools, checks);
  evaluatePorts(snapshot.ports, checks);
  const storageStatus = evaluateStorage(snapshot.storage, checks);
  evaluateDocker(snapshot.docker, checks);
  if (snapshot.database) evaluateDatabase(snapshot.database, checks);
  checks.push(
    makeCheck(
      'wsl',
      STATUS.INFO,
      snapshot.wsl.present
        ? `wsl present${snapshot.wsl.distro ? `; default distro ${snapshot.wsl.distro}` : ''}`
        : 'wsl not present',
    ),
  );
  evaluateEnv(snapshot.env, checks);

  const summary = { pass: 0, warn: 0, fail: 0, info: 0 };
  for (const check of checks) summary[check.status] += 1;

  const exitCode = summary.fail > 0 ? 1 : 0;

  // Separate batch-readiness evaluation (D-030). The global advisory in
  // `storage.status` is untouched; this only answers "may this batch start?".
  const readiness = evaluateStoragePolicy(
    snapshot.storage.probed ? snapshot.storage.freeGiB : null,
  );

  const report = {
    schemaVersion: REPORT_SCHEMA_VERSION,
    batch: BATCH,
    generatedAt: snapshot.generatedAt,
    host: snapshot.host,
    tools: snapshot.tools,
    ports: snapshot.ports,
    storage: {
      drive: snapshot.storage.drive,
      freeGiB: snapshot.storage.freeGiB,
      failBelowGiB: snapshot.storage.failBelowGiB,
      readinessTargetGiB: snapshot.storage.readinessTargetGiB,
      status: storageStatus,
      probed: snapshot.storage.probed,
      error: snapshot.storage.error,
    },
    readiness,
    docker: snapshot.docker,
    wsl: snapshot.wsl,
    env: snapshot.env,
    ...(snapshot.database ? { database: snapshot.database } : {}),
    checks,
    summary,
    exitCode,
  };

  return { report, exitCode };
}

/**
 * Remove any occurrence of a known secret value from rendered output.
 * Values shorter than four characters are ignored to avoid mangling prose.
 */
export function scrubSecrets(text, secrets = []) {
  const values = [...new Set(
    secrets.filter((value) => typeof value === 'string' && value.length >= 4),
  )].sort((a, b) => b.length - a.length);

  let output = String(text);
  for (const value of values) output = output.split(value).join('[REDACTED]');
  return output;
}

/** Render the report as stable, machine-readable JSON with secrets removed. */
export function renderJson(report, secrets = []) {
  return scrubSecrets(JSON.stringify(report, null, 2), secrets);
}

function pad(value, width) {
  return String(value).padEnd(width, ' ');
}

/** Render the report as readable text with secrets removed. */
export function renderText(report, secrets = []) {
  const lines = [];
  const { host, tools, ports, storage, docker, wsl, env, summary } = report;

  lines.push(`ParcelProof doctor report — batch ${report.batch}`);
  lines.push(`generated: ${report.generatedAt}`);
  lines.push('');

  lines.push('Host');
  lines.push(`  ${host.osName} ${host.osVersion} (${host.platform} ${host.arch})`);
  lines.push(`  timezone ${host.timezone} · ${host.cpus} CPUs · ${host.totalMemoryMiB} MiB RAM (${host.freeMemoryMiB} MiB free)`);
  lines.push('');

  lines.push('Tools');
  for (const tool of tools) {
    const flag = tool.present ? 'ok  ' : tool.required ? 'FAIL' : 'warn';
    const version = tool.version ?? (tool.note ? tool.note : 'present');
    lines.push(`  [${flag}] ${pad(tool.name, 16)} ${version}`);
  }
  lines.push('');

  lines.push('Ports');
  for (const entry of ports) {
    const flag = entry.available ? 'ok  ' : 'FAIL';
    lines.push(`  [${flag}] ${pad(entry.port, 6)} ${entry.purpose}`);
  }
  lines.push('');

  lines.push('Storage');
  lines.push(`  drive ${storage.drive} · ${storage.freeGiB ?? 'unknown'} GiB free`);
  lines.push(
    `  B01 failure threshold ${storage.failBelowGiB} GiB · B02/B07 readiness target ${storage.readinessTargetGiB} GiB`,
  );
  lines.push('');

  lines.push('Readiness (D-030)');
  for (const entry of report.readiness.batches) {
    lines.push(`  ${entry.message}`);
  }
  lines.push('');

  lines.push('Docker');
  if (!docker.present) {
    lines.push('  docker not found');
  } else if (!docker.daemonReachable) {
    lines.push(`  daemon unreachable: ${docker.error}`);
  } else {
    lines.push(`  daemon ${docker.serverVersion} · ${docker.containers.length} container(s), ${docker.foreignCount} outside the parcelproof project`);
    for (const container of docker.containers) {
      lines.push(`    - ${container.name} (${container.image}, ${container.state}, project ${container.project ?? 'none'})`);
    }
  }
  lines.push('');

  lines.push('Environment');
  lines.push(`  .env file: ${env.filePresent ? 'present' : 'not present'}`);
  lines.push(`  wsl: ${wsl.present ? `present (${wsl.distro ?? 'unknown distro'})` : 'not present'}`);
  const present = env.secrets.filter((secret) => secret.present).length;
  lines.push(`  secrets present: ${present} of ${env.secrets.length}`);
  for (const secret of env.secrets) {
    lines.push(`    ${pad(secret.name, 30)} ${secret.present ? `set (${secret.source})` : 'absent'}`);
  }
  lines.push('');

  if (report.database) {
    lines.push('Database (live)');
    lines.push(`  container ${report.database.container} · state ${report.database.state} · health ${report.database.health ?? 'none'}`);
    for (const entry of report.database.databases) {
      lines.push(`  database ${entry.name} owned by ${entry.owner}`);
    }
    lines.push(`  roles ${report.database.roles.map((role) => role.name).join(', ') || 'none'}`);
    lines.push(`  schema app owner ${report.database.schemaAppOwner ?? 'none'}`);
    lines.push('');
  }

  lines.push('Checks');
  for (const check of report.checks) {
    lines.push(`  [${pad(check.status, 4)}] ${pad(check.id, 22)} ${check.message}`);
  }
  lines.push('');
  lines.push(`Summary: ${summary.pass} pass, ${summary.warn} warn, ${summary.fail} fail, ${summary.info} info`);
  lines.push(`exit code: ${report.exitCode}`);

  return scrubSecrets(lines.join('\n'), secrets);
}

