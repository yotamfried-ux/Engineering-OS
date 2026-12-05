'use strict';
const assert = require('node:assert/strict');
const { test } = require('node:test');
const { buildAdmitNode } = require('./source_admission.cjs');
const productionPolicy = require('./source-admission.json');
const clone = structuredClone;
const repo = 'synthetic-owner/new-allowed-repo';
const approval = {repository: repo, commit: 'a'.repeat(40), tree: 'b'.repeat(40)};
function evaluate(config, body) {
  return new Function('$input', buildAdmitNode(config))({first: () => ({json:{body}})})[0].json;
}
test('admit a new repository by operator config only, exact immutable source', () => {
  const config = clone(productionPolicy);
  config.repositories.push(approval);
  const result = evaluate(config,{repository:'https://github.com/' + repo + '.git'});
  assert.deepEqual(result.target, approval);
  assert.equal(result.url, 'https://api.github.com/repos/' + repo + '/commits/' + approval.commit);
});
test('unadmitted source, alternate host, extra properties and caller commit rejected', () => {
  const existing = productionPolicy.repositories[0].repository;
  for (const body of [{repository:repo},{repository:'https://example.com/' + existing},
    {repository:existing,commit:approval.commit},{repository:existing,approved:true},
    {repository:existing + '?ref=main'},{repository:99},[],null]) {
    assert.throws(() => evaluate(productionPolicy,body), /REPOSITORY_/);
  }
});
test('reject malformed, duplicate, unpinned and over-broad operator policies', () => {
  for (const config of [
    {...productionPolicy,schema_version:2}, {...productionPolicy,allowAll:true},
    ...[{...approval,repository:'https://example.com/a/b'},{...approval,commit:'main'},
      {...approval,tree:'a'}, {...approval,capability:'execute'},
      {...approval,repository:productionPolicy.repositories[0].repository.toUpperCase()}]
      .map(x => ({...productionPolicy,repositories:[...productionPolicy.repositories,x]})),
  ]) assert.throws(() => buildAdmitNode(config), /ADMISSION_POLICY_INVALID/);
});
