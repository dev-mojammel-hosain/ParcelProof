// Read-only command helpers. No shell interpolation of user input.
// Windows resolves executables through PATHEXT; .cmd shims run via cmd.exe
// with a fixed literal command only.

import { execFileSync } from 'node:child_process';
import fs from 'node:fs';
import path from 'node:path';

const DEFAULT_TIMEOUT_MS = 5000;

/** Resolve an executable name against PATH and PATHEXT. Returns an absolute path or null. */
export function resolveCommand(name, { platform = process.platform, env = process.env } = {}) {
  const pathValue = env.PATH ?? env.Path ?? '';
  const directories = pathValue.split(path.delimiter).filter(Boolean);
  const extensions =
    platform === 'win32' ? (env.PATHEXT ?? '.COM;.EXE;.BAT;.CMD').split(';').filter(Boolean) : [''];

  for (const directory of directories) {
    for (const extension of extensions) {
      const candidate = path.join(directory, name + extension);
      try {
        if (fs.statSync(candidate).isFile()) return candidate;
      } catch {
        // keep looking
      }
    }
  }
  return null;
}

/** Run a command and capture raw buffers. Never throws. */
export function captureOutput(file, args, { timeoutMs = DEFAULT_TIMEOUT_MS, env = process.env } = {}) {
  try {
    const stdout = execFileSync(file, args, {
      timeout: timeoutMs,
      windowsHide: true,
      encoding: 'buffer',
      stdio: ['ignore', 'pipe', 'pipe'],
      env,
    });
    return { ok: true, stdout, stderr: Buffer.alloc(0), error: null };
  } catch (error) {
    return {
      ok: false,
      stdout: error.stdout ?? Buffer.alloc(0),
      stderr: error.stderr ?? Buffer.alloc(0),
      error: error.code ?? 'ERROR',
    };
  }
}

/** Decode a buffer that may be UTF-8 or UTF-16LE (wsl.exe writes UTF-16LE). */
export function decodeOutput(buffer) {
  if (!buffer || buffer.length === 0) return '';
  const buf = Buffer.isBuffer(buffer) ? buffer : Buffer.from(buffer);
  let nulAtOdd = 0;
  const probeLength = Math.min(buf.length, 64);
  for (let index = 1; index < probeLength; index += 2) {
    if (buf[index] === 0) nulAtOdd += 1;
  }
  const text = nulAtOdd > 8 ? buf.toString('utf16le') : buf.toString('utf8');
  return text.replace(/\u0000/g, '').replace(/^\uFEFF/, '').trim();
}

export function firstLine(text) {
  return String(text).split(/\r?\n/).map((line) => line.trim()).find(Boolean) ?? null;
}

/**
 * npm version. Prefers the version npm reports about itself when the doctor is
 * invoked through an npm script; otherwise asks npm directly.
 */
export function npmVersion({ platform = process.platform, env = process.env, timeoutMs = DEFAULT_TIMEOUT_MS } = {}) {
  const agent = env.npm_config_user_agent;
  if (typeof agent === 'string') {
    const match = /npm\/(\d+\.\d+\.\d+[^\s]*)/.exec(agent);
    if (match) return match[1];
  }
  if (platform === 'win32') {
    const comSpec = env.ComSpec ?? 'cmd.exe';
    const result = captureOutput(comSpec, ['/d', '/s', '/c', 'npm --version'], { timeoutMs, env });
    return result.ok ? firstLine(decodeOutput(result.stdout)) : null;
  }
  const npm = resolveCommand('npm', { platform, env });
  if (!npm) return null;
  const result = captureOutput(npm, ['--version'], { timeoutMs, env });
  return result.ok ? firstLine(decodeOutput(result.stdout)) : null;
}
