#!/usr/bin/env node
// ParcelProof task runner — one cross-platform entry point (D-007).
// Exit codes: 0 success, 1 a check failed, 2 usage error or task not implemented.

const TASKS = [
  { name: 'doctor', batch: 'B01', description: 'environment and port report (no secrets)', module: './tasks/doctor.mjs' },
  { name: 'init-env', batch: 'B02', description: 'generate local secrets into .env (git-ignored)', module: './tasks/init-env.mjs' },
  { name: 'up', batch: 'B02', description: 'start the parcelproof sandbox stack', module: './tasks/up.mjs' },
  { name: 'down', batch: 'B02', description: 'stop the parcelproof sandbox stack', module: './tasks/down.mjs' },
  { name: 'check', batch: 'B03', description: 'lint, typecheck, contract diff, tests', module: './tasks/check.mjs' },
  { name: 'migrate', batch: 'B04', description: 'apply Alembic migrations', module: './tasks/migrate.mjs' },
  { name: 'seed', batch: 'B05', description: 'create the sandbox identities and service credential', module: './tasks/seed.mjs' },
  { name: 'seed', batch: 'B05', description: 'load the fictional merchant and demo identities' },
  { name: 'probe-egress', batch: 'B07', description: 'prove the sandbox has no outbound access' },
  { name: 'fixtures', batch: 'B08', description: 'rebuild deterministic fixture files' },
  { name: 'workflows', batch: 'B14', description: 'validate and import sanitized n8n exports' },
  { name: 'e2e', batch: 'B18', description: 'Playwright browser tests' },
  { name: 'replay', batch: 'B25', description: 'paired replay of two bundles' },
  { name: 'perf', batch: 'B27', description: 'performance workloads' },
  { name: 'scan', batch: 'B28', description: 'secret and marker scan' },
  { name: 'heartbeat', batch: 'B29', description: 'scheduler-liveness probe' },
  { name: 'demo', batch: 'B30', description: 'reference walkthrough driver' },
  { name: 'backup', batch: 'B30', description: 'consistent dump of both databases' },
  { name: 'restore-check', batch: 'B30', description: 'restore into an isolated copy and reconcile' },
];

function usageText() {
  const width = Math.max(...TASKS.map((task) => task.name.length)) + 2;
  const lines = [
    'ParcelProof task runner',
    '',
    'Usage: node scripts/task.mjs <task> [options]',
    '',
    'Tasks:',
    ...TASKS.map(
      (task) => `  ${task.name.padEnd(width)}${task.batch}  ${task.description}${task.module ? '' : ' (not implemented yet)'}`,
    ),
    '',
    'Exit codes: 0 success, 1 check failed, 2 usage error or task not implemented.',
    '',
  ];
  return lines.join('\n');
}

async function main() {
  const argv = process.argv.slice(2);
  while (argv[0] === '--') argv.shift();
  const name = argv[0];

  if (!name) {
    process.stderr.write(usageText());
    return 2;
  }
  if (name === 'help' || name === '--help' || name === '-h') {
    process.stdout.write(usageText());
    return 0;
  }

  const task = TASKS.find((entry) => entry.name === name);
  if (!task) {
    process.stderr.write(`Unknown task: ${name}\n\n${usageText()}`);
    return 2;
  }
  if (!task.module) {
    process.stderr.write(`Task "${task.name}" is not implemented yet (planned for batch ${task.batch}).\n`);
    return 2;
  }

  try {
    const module = await import(new URL(task.module, import.meta.url).href);
    return await module.run(argv.slice(1));
  } catch (error) {
    process.stderr.write(`Task "${task.name}" failed: ${error?.message ?? error}\n`);
    return 1;
  }
}

process.exitCode = await main();
