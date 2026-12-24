// Reading environment templates and reporting secret *presence* only.
// A value is never returned to a renderer; only booleans and key names are.

import fs from 'node:fs';

/**
 * Every variable whose value must never be printed.
 * Keep this list aligned with .env.example (checked by tests/b01/env-example).
 */
export const SENSITIVE_KEYS = [
  'POSTGRES_SUPERUSER_PASSWORD',
  'PARCELPROOF_OWNER_PASSWORD',
  'PARCELPROOF_MIGRATOR_PASSWORD',
  'PARCELPROOF_APP_PASSWORD',
  'PARCELPROOF_MAINT_PASSWORD',
  'N8N_DB_PASSWORD',
  'N8N_ENCRYPTION_KEY',
  'N8N_RUNNERS_AUTH_TOKEN',
  'N8N_BASIC_AUTH_PASSWORD',
  'API_SESSION_SECRET',
  'API_CSRF_SECRET',
  'SEED_ANALYST_PASSWORD',
  'SEED_REVIEWER_PASSWORD',
  'SEED_LEAD_PASSWORD',
  'SEED_MAINTAINER_PASSWORD',
  'SEED_SERVICE_SECRET',
];

const PLACEHOLDER_PATTERNS = [
  /^$/,
  /^<.*>$/,
  /^change[-_ ]?me/i,
  /^replace[-_ ]?me/i,
  /^todo$/i,
  /^x+$/i,
];

/** True when a value is empty or an obvious placeholder, not a usable secret. */
export function isPlaceholderValue(value) {
  if (value === undefined || value === null) return true;
  const text = String(value).trim();
  return PLACEHOLDER_PATTERNS.some((pattern) => pattern.test(text));
}

/** Parse KEY=value lines. Comments and blank lines are ignored. */
export function parseEnvText(text) {
  const map = new Map();
  for (const rawLine of String(text).split(/\r?\n/)) {
    const line = rawLine.trim();
    if (line === '' || line.startsWith('#')) continue;
    const separator = line.indexOf('=');
    if (separator <= 0) continue;
    const key = line.slice(0, separator).trim();
    let value = line.slice(separator + 1).trim();
    const quoted =
      (value.startsWith('"') && value.endsWith('"') && value.length >= 2) ||
      (value.startsWith("'") && value.endsWith("'") && value.length >= 2);
    if (quoted) value = value.slice(1, -1);
    map.set(key, value);
  }
  return map;
}

/** Read a .env file if it exists; otherwise return null. */
export function readEnvFile(filePath) {
  try {
    return parseEnvText(fs.readFileSync(filePath, 'utf8'));
  } catch {
    return null;
  }
}

/**
 * Presence flags for every sensitive key. `source` is 'env-file',
 * 'process-env' or 'none'. Values are deliberately not included.
 */
export function collectSecretPresence({ envFile, processEnv }) {
  return SENSITIVE_KEYS.map((name) => {
    const fromFile = envFile?.get(name);
    if (!isPlaceholderValue(fromFile)) return { name, present: true, source: 'env-file' };
    const fromProcess = processEnv?.[name];
    if (!isPlaceholderValue(fromProcess)) return { name, present: true, source: 'process-env' };
    return { name, present: false, source: 'none' };
  });
}

/**
 * Actual secret values, used only to scrub output. Never serialise this.
 */
export function collectSecretValues({ envFile, processEnv }) {
  const values = new Set();
  for (const name of SENSITIVE_KEYS) {
    const fromFile = envFile?.get(name);
    if (!isPlaceholderValue(fromFile)) values.add(String(fromFile));
    const fromProcess = processEnv?.[name];
    if (!isPlaceholderValue(fromProcess)) values.add(String(fromProcess));
  }
  return [...values];
}
