'use strict';

const { planningContract } = require('./contract.cjs');
const { buildCases } = require('./vectors.cjs');

const source = planningContract.toString();
const vectors = buildCases();
const prepare = `${source}
const contract = planningContract();
return ${JSON.stringify(vectors)}.map((fixture) => {
  const prepared = contract.prepare(fixture.input);
  return { json: {
    ...fixture,
    planAvailable: prepared.plan !== null,
    canonicalPlan: prepared.plan ?? 'blocked',
    approvalText: prepared.approval ?? 'blocked'
  } };
});`;
const review = `${source}
const contract = planningContract();
const cases = $input.all().map(({ json }) => {
  const result = contract.review(json.input, json.planAvailable ? json.canonicalPlan : null,
    json.computedPlanSha256, json.computedApprovalSha256);
  return { name: json.name, expected: json.expected, actual: result.reason,
    status: result.status,
    matched: json.expected === result.reason && result.execution_authorized === false
      && result.release_authorized === false };
});
const failed = cases.filter((fixture) => !fixture.matched).length;
return [{ json: { scope: 'offline signed planning contract', passed: cases.length - failed, failed,
  cases, release_authorized: false, execution_authorized: false } }];`;

const codeNode = (name, jsCode) => ({ type: 'n8n-nodes-base.code', version: 2, config: {
  name, parameters: { language: 'javaScript', mode: 'runOnceForAllItems', jsCode },
} });
const hashNode = (name, result) => ({ type: 'n8n-nodes-base.crypto', version: 1, config: {
  name, parameters: { action: 'hash', type: 'SHA256', encoding: 'hex', dataPropertyName: result },
} });
function statement(variable, config, expression) {
  const literal = JSON.stringify(config);
  if (!expression) return `const ${variable} = node(${literal});`;
  const name = literal.lastIndexOf('}}}');
  return `const ${variable} = node(${literal.slice(0, name)}, "value": expr(${JSON.stringify(expression)})${literal.slice(name)});`;
}
console.log(`import { workflow, trigger, node, expr } from '@n8n/workflow-sdk';
const start = trigger({ type: 'n8n-nodes-base.manualTrigger', version: 1, config: { name: 'Manual research test' } });
${statement('prepare', codeNode('Prepare planning fixtures', prepare))}
${statement('planHash', hashNode('Recompute plan SHA-256', 'computedPlanSha256'), '{{ $json.canonicalPlan }}')}
${statement('approvalHash', hashNode('Recompute approval SHA-256', 'computedApprovalSha256'), '{{ $json.approvalText }}')}
${statement('review', codeNode('Review planning contract', review))}
export default workflow('eos-offline-research-planning-contract', '[DRAFT] EOS research API integration contract')
  .add(start).to(prepare).to(planHash).to(approvalHash).to(review);`);
