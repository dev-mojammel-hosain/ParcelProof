// Compose helpers. Every command is scoped to the `parcelproof` project and
// refuses to run when anything would resolve to a different project.

import path from 'node:path';

export const COMPOSE_PROJECT = 'parcelproof';
export const COMPOSE_FILE = path.join('infra', 'compose', 'compose.yaml');

/** Read the `name:` declared in a compose file (top level only). */
export function declaredProjectName(composeFileText) {
  for (const line of String(composeFileText).split(/\r?\n/)) {
    const match = /^name:\s*(\S+)\s*$/.exec(line);
    if (match) return match[1].replace(/^['"]|['"]$/g, '');
  }
  return null;
}

/**
 * Resolve the project name and refuse anything that is not `parcelproof`.
 * Throws with a precise reason so the caller can exit 2.
 */
export function resolveProjectName({ composeFileText, env = process.env } = {}) {
  const fromEnv = env.COMPOSE_PROJECT_NAME;
  if (typeof fromEnv === 'string' && fromEnv.trim() !== '' && fromEnv.trim() !== COMPOSE_PROJECT) {
    throw new Error(
      `COMPOSE_PROJECT_NAME is "${fromEnv}" but ParcelProof only operates on "${COMPOSE_PROJECT}"`,
    );
  }
  const declared = declaredProjectName(composeFileText);
  if (declared !== COMPOSE_PROJECT) {
    throw new Error(
      `compose file declares project "${declared ?? '(none)'}" but ParcelProof only operates on "${COMPOSE_PROJECT}"`,
    );
  }
  return COMPOSE_PROJECT;
}

/** Build the docker compose argv, always project-scoped. */
export function composeArgs({ repoRoot, envFile, args = [] }) {
  const base = [
    'compose',
    '-p',
    COMPOSE_PROJECT,
    '-f',
    path.join(repoRoot, COMPOSE_FILE),
  ];
  if (envFile) base.push('--env-file', envFile);
  return [...base, ...args];
}

/** Never allow a destructive volume flag through this runner. */
export function assertNoVolumeRemoval(args = []) {
  for (const arg of args) {
    if (arg === '-v' || arg === '--volumes' || arg === '--volumes=true') {
      throw new Error('removing volumes is not permitted through the task runner');
    }
  }
  return args;
}
