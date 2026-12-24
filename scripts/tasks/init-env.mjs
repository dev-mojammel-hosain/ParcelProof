// `init-env` — generate local secrets into a git-ignored .env file.
// Values are written to disk only; they are never printed.
// Exit codes: 0 written, 2 usage error or target already exists.

import crypto from 'node:crypto';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { SENSITIVE_KEYS, isPlaceholderValue } from '../lib/env-file.mjs';

const HERE = path.dirname(fileURLToPath(import.meta.url));
const REPO_ROOT = path.resolve(HERE, '..', '..');
const EXAMPLE_PATH = path.join(REPO_ROOT, '.env.example');

export const USAGE = 'Usage: node scripts/task.mjs init-env [--out <path>]';

function generateSecret() {
  return crypto.randomBytes(32).toString('base64url');
}

function defaultBackupDir() {
  return path.join(os.homedir(), 'parcelproof-backups');
}

const HEADER = [
  '# ParcelProof — local environment',
  '#',
  '# Generated locally by `npm run init-env`. Secrets are random and unique to',
  '# this machine. This file is git-ignored and must never be committed.',
  '# Run `npm run doctor` to confirm which secrets are set — values are never shown.',
  '',
].join('\n');

export async function run(argv = []) {
  let outPath = path.join(REPO_ROOT, '.env');

  for (let index = 0; index < argv.length; index += 1) {
    const arg = argv[index];
    if (arg === '--out') {
      const next = argv[index + 1];
      if (!next || next.startsWith('--')) {
        process.stderr.write('--out requires a path\n');
        process.stderr.write(`${USAGE}\n`);
        return 2;
      }
      outPath = path.resolve(process.cwd(), next);
      index += 1;
    } else if (arg === '--help' || arg === '-h') {
      process.stdout.write(`${USAGE}\n`);
      return 0;
    } else {
      process.stderr.write(`Unknown option: ${arg}\n`);
      process.stderr.write(`${USAGE}\n`);
      return 2;
    }
  }

  if (fs.existsSync(outPath)) {
    process.stderr.write(
      `Refusing to overwrite: ${outPath} already exists. Remove it yourself if you intend to regenerate secrets.\n`,
    );
    return 2;
  }

  let example;
  try {
    example = fs.readFileSync(EXAMPLE_PATH, 'utf8');
  } catch {
    process.stderr.write(`Cannot read ${EXAMPLE_PATH}\n`);
    return 1;
  }

  const generated = [];
  const output = [];
  for (const rawLine of example.split(/\r?\n/)) {
    const trimmed = rawLine.trim();
    if (trimmed === '' || trimmed.startsWith('#')) {
      output.push(rawLine);
      continue;
    }
    const separator = trimmed.indexOf('=');
    if (separator <= 0) {
      output.push(rawLine);
      continue;
    }
    const key = trimmed.slice(0, separator).trim();
    const value = trimmed.slice(separator + 1).trim();

    if (SENSITIVE_KEYS.includes(key)) {
      output.push(`${key}=${generateSecret()}`);
      generated.push(key);
    } else if (key === 'BACKUP_DIR' && isPlaceholderValue(value)) {
      output.push(`${key}=${defaultBackupDir()}`);
    } else {
      output.push(`${key}=${value}`);
    }
  }

  fs.mkdirSync(path.dirname(outPath), { recursive: true });
  fs.writeFileSync(outPath, `${HEADER}${output.join('\n')}\n`, { encoding: 'utf8', mode: 0o600 });
  try {
    fs.chmodSync(outPath, 0o600);
  } catch {
    // Windows has no POSIX mode; the file stays inside the user profile.
  }

  process.stdout.write(`Wrote ${outPath}\n`);
  process.stdout.write(`Generated ${generated.length} secrets: ${generated.join(', ')}\n`);
  process.stdout.write('Non-secret defaults copied from .env.example. Values are not printed.\n');
  return 0;
}
