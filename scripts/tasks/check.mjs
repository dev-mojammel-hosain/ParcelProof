// `check` task — the local CI gate (D-020).
//
// Everything Python runs inside the pinned 3.13 image (D-004, WCH-005): lint,
// format check, the pytest suite and the contract diff. Exit codes:
//   0 every step passed, 1 a step failed, 2 usage error.

import { spawnSync } from 'node:child_process';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { composeArgs } from '../lib/compose.mjs';

const HERE = path.dirname(fileURLToPath(import.meta.url));
const REPO_ROOT = path.resolve(HERE, '..', '..');

export const USAGE = [
  'Usage: node scripts/task.mjs check [options] [<pytest path> ...]',
  '',
  'Options:',
  '  --contract   only the OpenAPI / reason-code contract diff',
  '  --lint       only ruff check and ruff format --check',
  '  --tests      only pytest',
  '  --all        lint, tests and contract (default)',
  '  --update     regenerate contracts/*.json from the application',
  '  -h, --help   show this message',
  '',
  'A path such as services/api/tests/test_health.py is mapped into the container.',
].join('\n');

const SERVICE = 'api-test';
const IMAGE = 'parcelproof-api:test';
const TIMEOUT_MS = 900_000;

const MODES = new Set(['all', 'contract', 'lint', 'tests', 'help']);

export function parseArgs(argv = []) {
  const options = { mode: 'all', update: false, paths: [] };
  const positional = [];

  for (const arg of argv) {
    if (arg === '--contract' || arg === '--lint' || arg === '--tests' || arg === '--all') {
      options.mode = arg.slice(2);
    } else if (arg === '--update') {
      options.update = true;
    } else if (arg === '--help' || arg === '-h') {
      options.mode = 'help';
    } else if (arg.startsWith('--')) {
      throw new Error(`Unknown option: ${arg}`);
    } else {
      positional.push(arg);
    }
  }

  if (!MODES.has(options.mode)) throw new Error(`Unknown mode: ${options.mode}`);
  // A bare path means "run those tests", not the whole gate.
  if (positional.length > 0 && options.mode === 'all') options.mode = 'tests';
  options.paths = positional.map(toContainerPath);
  return options;
}

/** Map a repository path onto its location inside the container. */
export function toContainerPath(value) {
  const normalised = value.replace(/\\/g, '/');
  const marker = 'services/api/';
  const index = normalised.indexOf(marker);
  if (index >= 0) return normalised.slice(index + marker.length);
  return normalised;
}

function compose(args, { timeout = TIMEOUT_MS } = {}) {
  const argv = composeArgs({ repoRoot: REPO_ROOT, envFile: path.join(REPO_ROOT, '.env'), args });
  return spawnSync('docker', argv, { cwd: REPO_ROOT, encoding: 'utf8', timeout, env: process.env });
}

function imageExists() {
  return spawnSync('docker', ['image', 'inspect', IMAGE], { encoding: 'utf8' }).status === 0;
}

function runInService(args, { noDeps }) {
  const runArgs = ['run', '--rm'];
  if (noDeps) runArgs.push('--no-deps');
  runArgs.push(SERVICE, ...args);
  return compose(runArgs);
}

function report(name, result) {
  const output = `${result.stdout ?? ''}${result.stderr ?? ''}`.trim();
  if (output) process.stdout.write(`${output}\n`);
  process.stdout.write(`[${result.status === 0 ? 'pass' : 'fail'}] ${name}\n`);
  return result.status === 0;
}

function stepsFor(options) {
  const steps = [];
  if (options.mode === 'lint' || options.mode === 'all') {
    // `alembic` is linted too: a revision is code and is reviewed like code.
    steps.push({ name: 'ruff check', args: ['ruff', 'check', 'app', 'tests', 'alembic'], noDeps: true });
    steps.push({
      name: 'ruff format --check',
      args: ['ruff', 'format', '--check', 'app', 'tests', 'alembic'],
      noDeps: true,
    });
  }
  if (options.mode === 'tests' || options.mode === 'all') {
    steps.push({
      name: 'pytest',
      args: ['python', '-m', 'pytest', '-q', '-m', 'not contract', ...options.paths],
      noDeps: false,
    });
  }
  if (options.mode === 'contract' || options.mode === 'all') {
    steps.push({ name: 'contract diff', args: ['python', '-m', 'pytest', '-q', '-m', 'contract'], noDeps: true });
  }
  return steps;
}

function updateContracts() {
  const commands = [
    ['openapi', 'contracts/openapi.json'],
    ['reason-codes', 'contracts/reason-codes.json'],
  ];
  for (const [name, target] of commands) {
    const result = spawnSync(
      'docker',
      [
        'run',
        '--rm',
        '-v',
        `${path.join(REPO_ROOT, 'services', 'api')}:/app:ro`,
        '-v',
        `${path.join(REPO_ROOT, 'contracts')}:/contracts`,
        '-w',
        '/app',
        IMAGE,
        'python',
        '-m',
        'app.tools.export_contracts',
        name,
        '--out',
        `/contracts/${path.basename(target)}`,
      ],
      { cwd: REPO_ROOT, encoding: 'utf8', timeout: TIMEOUT_MS },
    );
    if (!report(`export ${target}`, result)) return 1;
  }
  return 0;
}

export async function run(argv = []) {
  let options;
  try {
    options = parseArgs(argv);
  } catch (error) {
    process.stderr.write(`${error.message}\n${USAGE}\n`);
    return 2;
  }
  if (options.mode === 'help') {
    process.stdout.write(`${USAGE}\n`);
    return 0;
  }

  if (!imageExists()) {
    process.stdout.write(`building ${IMAGE}\n`);
    if (!report('build api-test', compose(['build', SERVICE]))) return 1;
  }

  if (options.update) {
    const status = updateContracts();
    if (status !== 0) return status;
  }

  for (const step of stepsFor(options)) {
    if (!report(step.name, runInService(step.args, { noDeps: step.noDeps }))) return 1;
  }
  return 0;
}
