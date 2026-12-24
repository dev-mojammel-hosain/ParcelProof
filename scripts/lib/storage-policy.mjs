// Stage-specific storage readiness policy (D-030, product owner decision).
//
// The doctor keeps its global advisory: below 20 GiB is a warning, below 10 GiB
// is a hard failure. This module adds a *separate* per-batch evaluation so a
// small, well-measured step is not blocked by the margin needed for a later,
// image-heavy one.

export const STORAGE_BANDS = {
  hardFailBelowGiB: 10,
  b02MinimumGiB: 15,
  preferredGiB: 20,
};

/**
 * Batch gates. Reassess storage before every entry here — the table is the one
 * place the policy lives.
 */
export const BATCH_GATES = [
  { batch: 'B02', minGiB: 15, label: 'PostgreSQL 18.7 image and database volume' },
  { batch: 'B07', minGiB: 20, label: 'n8n, runners and supporting images' },
];

/** The batch whose gate `up` currently enforces. Moves to B07 at 20 GiB. */
export const CURRENT_STAGE = 'B02';

export const STATES = ['blocked', 'insufficient', 'permitted-with-monitoring', 'preferred'];

function isReading(value) {
  return typeof value === 'number' && Number.isFinite(value);
}

/** Evaluate one batch gate against a free-space reading in GiB. */
export function stateForBatch(freeGiB, minGiB) {
  if (!isReading(freeGiB)) return 'blocked';
  if (freeGiB < STORAGE_BANDS.hardFailBelowGiB) return 'blocked';
  if (freeGiB < minGiB) return 'insufficient';
  if (freeGiB < STORAGE_BANDS.preferredGiB) return 'permitted-with-monitoring';
  return 'preferred';
}

export function currentStageMinimumGiB() {
  const gate = BATCH_GATES.find((entry) => entry.batch === CURRENT_STAGE);
  return gate ? gate.minGiB : STORAGE_BANDS.preferredGiB;
}

function messageFor(gate, state, freeGiB) {
  const { batch, minGiB } = gate;
  const preferred = STORAGE_BANDS.preferredGiB;
  if (!isReading(freeGiB)) return `${batch} blocked: free space could not be measured`;
  switch (state) {
    case 'blocked':
      return (
        `${batch} blocked: ${freeGiB} GiB free is below the ${STORAGE_BANDS.hardFailBelowGiB} GiB ` +
        `hard-failure floor (needs ${minGiB} GiB)`
      );
    case 'insufficient':
      return `${batch} insufficient: ${freeGiB} GiB free is below the ${minGiB} GiB requirement`;
    case 'permitted-with-monitoring':
      return (
        `${batch} permitted with monitoring: ${freeGiB} GiB free meets the ${minGiB} GiB minimum; ` +
        `the ${preferred} GiB advisory is not met`
      );
    default:
      return `${batch} preferred: ${freeGiB} GiB free meets the ${minGiB} GiB requirement and the ${preferred} GiB advisory`;
  }
}

/**
 * Evaluate the whole policy. `globalStatus` mirrors the doctor's existing
 * storage status so the 20 GiB advisory stays visible and unchanged.
 */
export function evaluateStoragePolicy(freeGiB) {
  const known = isReading(freeGiB);
  const globalStatus = !known
    ? 'fail'
    : freeGiB < STORAGE_BANDS.hardFailBelowGiB
      ? 'fail'
      : freeGiB < STORAGE_BANDS.preferredGiB
        ? 'warn'
        : 'pass';

  const batches = BATCH_GATES.map((gate) => {
    const state = stateForBatch(freeGiB, gate.minGiB);
    return {
      batch: gate.batch,
      minGiB: gate.minGiB,
      label: gate.label,
      state,
      message: messageFor(gate, state, freeGiB),
    };
  });

  return {
    advisoryTargetGiB: STORAGE_BANDS.preferredGiB,
    hardFailBelowGiB: STORAGE_BANDS.hardFailBelowGiB,
    globalStatus,
    batches,
  };
}
