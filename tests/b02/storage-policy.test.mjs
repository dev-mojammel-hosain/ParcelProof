// B02 — stage-specific storage readiness policy (D-030).
// Pure function, no Docker, no disk: every band is simulated.

import { test } from 'node:test';
import assert from 'node:assert/strict';
import {
  BATCH_GATES,
  STORAGE_BANDS,
  evaluateStoragePolicy,
  stateForBatch,
  currentStageMinimumGiB,
} from '../../scripts/lib/storage-policy.mjs';

function batchState(policy, batch) {
  return policy.batches.find((entry) => entry.batch === batch).state;
}

test('storage policy: the bands are the product owner decision', () => {
  assert.equal(STORAGE_BANDS.hardFailBelowGiB, 10);
  assert.equal(STORAGE_BANDS.b02MinimumGiB, 15);
  assert.equal(STORAGE_BANDS.preferredGiB, 20);
});

test('storage policy: B02 needs 15 GiB and B07 keeps the 20 GiB requirement', () => {
  const b02 = BATCH_GATES.find((entry) => entry.batch === 'B02');
  const b07 = BATCH_GATES.find((entry) => entry.batch === 'B07');
  assert.equal(b02.minGiB, 15);
  assert.equal(b07.minGiB, 20);
});

test('storage policy: below 10 GiB is a hard failure for every batch', () => {
  const policy = evaluateStoragePolicy(9.4);
  assert.equal(policy.globalStatus, 'fail');
  assert.equal(batchState(policy, 'B02'), 'blocked');
  assert.equal(batchState(policy, 'B07'), 'blocked');
});

test('storage policy: 10 to below 15 GiB is insufficient for B02', () => {
  const policy = evaluateStoragePolicy(12);
  assert.equal(policy.globalStatus, 'warn');
  assert.equal(batchState(policy, 'B02'), 'insufficient');
  assert.equal(batchState(policy, 'B07'), 'insufficient');
});

test('storage policy: 15 to below 20 GiB permits B02 with monitoring', () => {
  for (const freeGiB of [15, 17.45, 18.77, 19.99]) {
    const policy = evaluateStoragePolicy(freeGiB);
    assert.equal(policy.globalStatus, 'warn', `global status at ${freeGiB}`);
    assert.equal(batchState(policy, 'B02'), 'permitted-with-monitoring', `B02 at ${freeGiB}`);
    assert.equal(batchState(policy, 'B07'), 'insufficient', `B07 at ${freeGiB}`);
  }
});

test('storage policy: 20 GiB or above is preferred for both batches', () => {
  for (const freeGiB of [20, 25.5]) {
    const policy = evaluateStoragePolicy(freeGiB);
    assert.equal(policy.globalStatus, 'pass', `global status at ${freeGiB}`);
    assert.equal(batchState(policy, 'B02'), 'preferred');
    assert.equal(batchState(policy, 'B07'), 'preferred');
  }
});

test('storage policy: band edges are exact', () => {
  assert.equal(evaluateStoragePolicy(10).globalStatus, 'warn');
  assert.equal(batchState(evaluateStoragePolicy(10), 'B02'), 'insufficient');
  assert.equal(batchState(evaluateStoragePolicy(14.99), 'B02'), 'insufficient');
  assert.equal(batchState(evaluateStoragePolicy(15), 'B02'), 'permitted-with-monitoring');
  assert.equal(evaluateStoragePolicy(20).globalStatus, 'pass');
});

test('storage policy: an unknown reading blocks every batch', () => {
  for (const value of [null, undefined, Number.NaN]) {
    const policy = evaluateStoragePolicy(value);
    assert.equal(policy.globalStatus, 'fail');
    assert.equal(batchState(policy, 'B02'), 'blocked');
  }
});

test('storage policy: the advisory target stays visible alongside the batch gate', () => {
  const policy = evaluateStoragePolicy(18.77);
  assert.equal(policy.advisoryTargetGiB, 20);
  assert.match(policy.batches.find((entry) => entry.batch === 'B02').message, /15 GiB/);
  assert.match(policy.batches.find((entry) => entry.batch === 'B07').message, /20 GiB/);
});

test('storage policy: the current stage floor for up is 15 GiB', () => {
  assert.equal(currentStageMinimumGiB(), 15);
});

test('storage policy: stateForBatch applies the same rules directly', () => {
  assert.equal(stateForBatch(8, 15), 'blocked');
  assert.equal(stateForBatch(12, 15), 'insufficient');
  assert.equal(stateForBatch(16, 15), 'permitted-with-monitoring');
  assert.equal(stateForBatch(19, 20), 'insufficient');
  assert.equal(stateForBatch(21, 20), 'preferred');
});
