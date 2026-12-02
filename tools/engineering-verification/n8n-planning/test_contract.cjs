'use strict';

const assert = require('node:assert/strict');
const { createHash } = require('node:crypto');
const test = require('node:test');
const { planningContract } = require('./contract.cjs');
const { buildCases } = require('./vectors.cjs');

function hash(value) {
  return createHash('sha256').update(value ?? '').digest('hex');
}

for (const { name, input, expected } of buildCases()) {
  test(name, () => {
    const contract = planningContract();
    const prepared = contract.prepare(input);
    const observed = contract.review(input, prepared.plan, hash(prepared.plan), hash(prepared.approval));
    assert.equal(observed.reason, expected);
    assert.equal(observed.execution_authorized, false);
    assert.equal(observed.release_authorized, false);
    assert.equal(observed.status, expected === 'RESEARCH_PLAN' ? 'DRAFT_VERIFIED' : 'BLOCKED');
  });
}
