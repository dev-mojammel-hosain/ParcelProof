// `doctor` task: probe the host read-only, evaluate, render, optionally save.
// Exit codes: 0 all checks pass, 1 a check failed, 2 usage error.

import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { evaluateDoctor, renderJson, renderText } from '../lib/doctor-core.mjs';
import { probeDatabase } from '../lib/db-probe.mjs';
import { collectSnapshot } from '../lib/probe.mjs';

const HERE = path.dirname(fileURLToPath(import.meta.url));
const REPO_ROOT = path.resolve(HERE, '..', '..');

export const USAGE = 'Usage: node scripts/task.mjs doctor [--json] [--db] [--out <file>]';

export async function run(argv = []) {
  let asJson = false;
  let outPath = null;
  let withDb = false;

  for (let index = 0; index < argv.length; index += 1) {
    const arg = argv[index];
    if (arg === '--json') {
      asJson = true;
    } else if (arg === '--db') {
      withDb = true;
    } else if (arg === '--out') {
      const next = argv[index + 1];
      if (!next || next.startsWith('--')) {
        process.stderr.write('--out requires a path\n');
        process.stderr.write(`${USAGE}\n`);
        return 2;
      }
      outPath = next;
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

  const { snapshot, secretValues } = await collectSnapshot({ repoRoot: REPO_ROOT });
  if (withDb) snapshot.database = probeDatabase();
  const { report, exitCode } = evaluateDoctor(snapshot);
  const jsonText = renderJson(report, secretValues);

  if (outPath) {
    const target = path.resolve(process.cwd(), outPath);
    fs.mkdirSync(path.dirname(target), { recursive: true });
    fs.writeFileSync(target, `${jsonText}\n`, 'utf8');
  }

  process.stdout.write(`${asJson ? jsonText : renderText(report, secretValues)}\n`);
  return exitCode;
}
