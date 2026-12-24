// B03 — the committed contracts must describe the application and stay canonical.

import { test } from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..', '..');
const OPENAPI = path.join(ROOT, 'contracts', 'openapi.json');
const REASON_CODES = path.join(ROOT, 'contracts', 'reason-codes.json');

const openapiText = fs.readFileSync(OPENAPI, 'utf8');
const openapi = JSON.parse(openapiText);
const codesText = fs.readFileSync(REASON_CODES, 'utf8');
const codes = JSON.parse(codesText);

/** Deep sort, so a re-render is comparable regardless of key order. */
function canonical(value) {
  if (Array.isArray(value)) return value.map(canonical);
  if (value && typeof value === 'object') {
    return Object.fromEntries(
      Object.keys(value)
        .sort()
        .map((key) => [key, canonical(value[key])]),
    );
  }
  return value;
}

test('both contract files are committed and parse as JSON', () => {
  assert.ok(fs.existsSync(OPENAPI), 'contracts/openapi.json is missing');
  assert.ok(fs.existsSync(REASON_CODES), 'contracts/reason-codes.json is missing');
  assert.equal(typeof openapi, 'object');
  assert.equal(typeof codes, 'object');
});

test('the OpenAPI document is canonical and reproducible', () => {
  const expected = `${JSON.stringify(canonical(openapi), null, 2)}\n`;
  assert.equal(openapiText, expected, 'contracts/openapi.json is not in canonical form');
  assert.ok(openapiText.endsWith('\n'), 'the contract file must end with a newline');
});

test('the reason-code document is canonical and reproducible', () => {
  const expected = `${JSON.stringify(canonical(codes), null, 2)}\n`;
  assert.equal(codesText, expected, 'contracts/reason-codes.json is not in canonical form');
});

test('the document identifies the service and version', () => {
  assert.equal(openapi.info.title, 'ParcelProof API');
  assert.equal(openapi.info.version, '0.1.0');
  assert.equal(openapi.openapi.startsWith('3.'), true);
});

test('exactly the two health routes are documented', () => {
  const healthPaths = Object.keys(openapi.paths).filter((route) => route.startsWith('/health/'));
  assert.deepEqual(healthPaths.sort(), ['/health/live', '/health/ready']);
});

test('no probe or internal route leaks into the contract', () => {
  for (const route of Object.keys(openapi.paths)) {
    assert.equal(route.startsWith('/_probe'), false, `${route} must not be documented`);
    assert.equal(route.startsWith('/internal'), false, `${route} must not be documented`);
  }
});

test('the error envelope is part of the documented schema', () => {
  const envelope = openapi.components.schemas.ErrorEnvelope;
  assert.ok(envelope, 'ErrorEnvelope schema is missing');
  assert.deepEqual(envelope.required.sort(), ['code', 'message', 'trace_id']);
});

test('readiness documents a 503 response that references the envelope', () => {
  const responses = openapi.paths['/health/ready'].get.responses;
  const schema = responses['503'].content['application/json'].schema;
  assert.match(schema.$ref, /ErrorEnvelope$/);
});

test('every documented error status has a stable reason code', () => {
  const byStatus = new Map(codes.error_codes.map((entry) => [entry.http_status, entry.code]));
  for (const status of [401, 403, 404, 409, 410, 413, 422, 500, 503]) {
    assert.ok(byStatus.has(status), `no code documented for status ${status}`);
  }
  const unique = new Set(codes.error_codes.map((entry) => entry.code));
  assert.equal(unique.size, codes.error_codes.length, 'duplicate error codes');
  assert.equal(codes.code_count, codes.error_codes.length);
});

test('business reason codes stay empty until the reconciliation rules land', () => {
  assert.deepEqual(codes.reason_codes, []);
  assert.match(codes.note, /B12\/B13/);
});

test('no contract file contains a credential, DSN or userinfo', () => {
  for (const [name, text] of [
    ['openapi.json', openapiText],
    ['reason-codes.json', codesText],
  ]) {
    for (const fragment of ['postgresql://', 'postgresql+psycopg', 'password=', 'api_key']) {
      assert.equal(text.includes(fragment), false, `${name} must not contain "${fragment}"`);
    }
  }
});
