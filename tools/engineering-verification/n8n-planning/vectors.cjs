'use strict';

const { createHash } = require('node:crypto');
const { planningContract } = require('./contract.cjs');
const fixture = require('./fixture.json');

function buildCases() {
  const contract = planningContract();
  const cases = [];
  function add(name, expected, mutate = () => {}, rehash = false) {
    const input = JSON.parse(JSON.stringify(fixture));
    mutate(input);
    if (rehash) {
      input.response.body.sha256 = createHash('sha256')
        .update(contract.canonical(input.response.body.plan)).digest('hex');
    }
    cases.push({ name, input, expected });
  }
  add('Local API response', 'RESEARCH_PLAN');
  add('Unknown request field', 'INVALID_REQUEST', (input) => { input.request.url = 'unused'; });
  add('Truncated signature', 'INVALID_REQUEST', (input) => { input.request.signature = 'YQ=='; });
  add('Different approval bytes', 'APPROVAL_DIGEST_MISMATCH', (input) => { input.request.approval = 'e30='; });
  add('Upstream authentication refusal', 'UPSTREAM_REJECTED', (input) => { input.response.statusCode = 401; });
  add('Response without plan', 'INVALID_RESPONSE', (input) => { delete input.response.body.plan; });
  add('Changed plan bytes', 'PLAN_DIGEST_MISMATCH', (input) => { input.response.body.plan.approval_ref = 'modified'; });
  add('Wrong target with matching digest', 'SCOPE_BINDING_MISMATCH', (input) => {
    input.response.body.plan.target.commit = '0'.repeat(40);
  }, true);
  add('Wrong policy with matching digest', 'SCOPE_BINDING_MISMATCH', (input) => {
    input.response.body.plan.policy_sha256 = '0'.repeat(64);
  }, true);
  add('Unsafe authority with matching digest', 'UNSAFE_PLAN', (input) => {
    input.response.body.plan.execution_authorized = true;
  }, true);
  add('Unexpected check with matching digest', 'CHECK_SET_MISMATCH', (input) => {
    const check = input.response.body.plan.checks[0];
    check.check_id = 'other';
    check.plan_check_id = '.:other';
  }, true);
  add('Duplicate check with matching digest', 'INVALID_CHECKS', (input) => {
    input.response.body.plan.checks.push({ ...input.response.body.plan.checks[0] });
  }, true);
  add('Passing check with matching digest', 'INVALID_CHECKS', (input) => {
    input.response.body.plan.checks[0].status = 'PASS';
  }, true);
  return cases;
}

module.exports = { buildCases };
