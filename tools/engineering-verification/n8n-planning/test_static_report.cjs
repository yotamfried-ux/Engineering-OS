'use strict';

const assert = require('node:assert/strict');
const test = require('node:test');
const snapshot = require('./autonomous-repository-lane-static-report.workflow.json');

const terminal = snapshot.nodes.find(node => node.name === 'Verify advisory results and issue report');
const evaluate = new Function('$input', '$', terminal.parameters.jsCode);

function report({ requirements, seed, advisoryUnavailable = false, invalidInventory = false } = {}) {
 const target = { repository: 'fixture/sample', commit: 'a'.repeat(40), tree: 'b'.repeat(40) };
 const docs = [];
 if (requirements !== undefined) docs.push({path: 'requirements.txt', sha: 'c'.repeat(40), text: requirements});
 if (seed !== undefined) docs.push({path: 'supabase/config.toml', sha: 'd'.repeat(40), text: seed});
 const paths = ['package.json', ...docs.map(doc => doc.path)];
 const advisory = {statusCode: 200, body: {results: [
  {vulns: [{id: 'GHSA-35jh-r3h4-6jhm', modified: '2025-01-01'}]}, {},
 ]}};
 const upstream = {
  'Verify and issue scoped report': {
   target, counts: {pass: 1, fail: 0, blocked: 0}, limitations: [],
   planned_checks: [{id: 'runtime', status: 'NOT_TESTED'}],
   execution_authorized: false, release_authorized: false, decision: 'NO_GO',
  },
  'Plan public npm advisory queries': {
   selected: [{name: 'example', version: '1.0.0', locations: ['package-lock.json']}],
   eligible: 1, excluded: [], omitted: 0, locks: 1, request: {queries: [{}, {}]},
  },
  'Verify source and extract metadata': {
   target, docs, pythonOmitted: [], seedConfigOmitted: [],
   input: {paths, complete: true}, integrity: {files: paths.length, tree_objects_rehashed: invalidInventory ? 0 : 1},
  },
 };
 return evaluate(
  {first: () => ({json: advisoryUnavailable ? {statusCode: 503} : advisory})},
  name => ({first: () => ({json: upstream[name]})}),
 )[0].json;
}

test('a verified unpinned requirement appears in the terminal finding status', () => {
 const result = report({requirements: 'example>=1'});
 assert.equal(result.python_pin_check.files[0].counts.unpinned, 1);
 assert.equal(result.status, 'STATIC_FINDINGS');
 assert.deepEqual(result.static_check_summary.finding_checks, ['python_pins']);
});

test('incomplete Python or Supabase checks prevent a scoped-complete terminal status', () => {
 for (const [input, check] of [[{requirements: '-r extra.txt'}, 'python_pins'], [{seed: '[db.seed]'}, 'supabase_seed']]) {
  const result = report(input);
  assert.equal(result.status, 'PARTIAL');
  assert.deepEqual(result.static_check_summary.incomplete_checks, [check]);
 }
});

test('confirmed observations and independent gaps coexist in one terminal report', () => {
 const result = report({requirements: 'example>=1\n-r extra.txt', advisoryUnavailable: true});
 assert.equal(result.status, 'STATIC_FINDINGS');
 assert.deepEqual(result.static_check_summary.finding_checks, ['python_pins']);
 assert.deepEqual(result.static_check_summary.incomplete_checks, ['npm_advisories', 'python_pins']);
 assert.equal(result.advisory_scan.status, 'BLOCKED');
 assert.equal(result.python_pin_check.status, 'PARTIAL');
 assert.equal(result.native_execution.status, 'BLOCKED');
 assert.equal(result.release_authorized, false);
 assert.equal(result.decision, 'NO_GO');
});

test('unavailable advisory results and failed inventory remain explicit blockers', () => {
 assert.equal(report({advisoryUnavailable: true}).status, 'BLOCKED');
 const result = report({invalidInventory: true});
 assert.equal(result.status, 'BLOCKED');
 assert.deepEqual(result.static_check_summary.incomplete_checks, ['component_inventory']);
});

test('scoped completion preserves untested checks and grants no release authority', () => {
 const result = report();
 assert.equal(result.status, 'SCOPED_STATIC_CHECKS_COMPLETE');
 assert.deepEqual(result.static_check_summary.untested_checks, ['python_pins', 'supabase_migrations', 'supabase_seed']);
 assert.deepEqual(result.planned_checks, [{id: 'runtime', status: 'NOT_TESTED'}]);
 assert.equal(result.component_coverage.status, 'REVIEW_REQUIRED');
 assert.equal(result.release_authorized, false);
});

test('workflow snapshot contains the generated one-node operation', () => {
 const { build } = require('./build_static_report.cjs');
 const base = require('./autonomous-repository-lane-component-coverage.workflow.json');
 const operation = build(base);
 const expected = base.nodes.map(node => node.name === operation.nodeName
  ? { ...node, parameters: { ...node.parameters, ...operation.parameters } }
  : node);
 assert.deepEqual(snapshot.nodes, expected);
 assert.deepEqual(snapshot.connections, base.connections);
 assert.deepEqual(snapshot.settings, base.settings);
 assert.equal(snapshot.active, false);
});
