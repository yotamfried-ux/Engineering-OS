'use strict';

const assert = require('node:assert/strict');
const test = require('node:test');
const snapshot = require('./autonomous-repository-lane-non-npm.candidate.workflow.json');

const target = {repository: 'fixture/verification', commit: 'a'.repeat(40), tree: 'b'.repeat(40)};
const entry = (path, sha = 'c'.repeat(40), size = 15) => ({path, sha, size, type: 'blob', mode: '100644'});

function run(name, rows, state) {
 const node = snapshot.nodes.find(node => node.name === name);
 const evaluate = new Function('$input', '$', '$execution', '$workflow', node.parameters.jsCode);
 const result = evaluate(
  {first: () => ({json: rows[0]}), all: () => rows.map(json => ({json}))},
  key => {
   assert.ok(Object.hasOwn(state, key), 'unavailable node: ' + key);
   return {first: () => ({json: state[key]})};
  },
  {id: 'local-fixture-run'},
  {id: snapshot.id},
 );
 state[name] = result[0].json;
 return state[name];
}

function plan(entries) {
 const state = {'Admit repository': {target}};
 const input = {statusCode: 200, tree_verified_objects: 2, body: {sha: target.tree, truncated: false, tree: entries}};
 run('Plan source acquisition', [input], state);
 return state;
}

function report(state, rows, advisories) {
 for (const name of [
  'Verify source and extract metadata', 'Discover project', 'Compile draft policy',
  'Execute static dependency checks', 'Verify and issue scoped report', 'Plan public npm advisory queries',
 ]) {
  rows = [run(name, rows, state)];
 }
 return run('Verify advisory results and issue report', advisories ? [advisories] : rows, state);
}

test('a Python-only source report preserves an unpinned declaration and skips npm advisories', () => {
 const source = entry('requirements.txt');
 const state = plan([source]);
 const result = report(state, [{sha: source.sha, observed_sha: source.sha, body: 'example>=1'}]);
 assert.equal(state['Plan public npm advisory queries'].request, null);
 assert.equal(state['Verify and issue scoped report'].status, 'NOT_TESTED');
 assert.equal(result.status, 'STATIC_FINDINGS');
 assert.deepEqual(result.static_check_summary.finding_checks, ['python_pins']);
 assert.equal(result.advisory_scan.status, 'NOT_TESTED');
 assert.equal(result.native_execution.status, 'BLOCKED');
 assert.equal(result.decision, 'NO_GO');
});

test('path-only Supabase checks retain duplicate findings when no blobs were selected', () => {
 const state = plan([entry('supabase/migrations/001_one.sql'), entry('supabase/migrations/001_two.sql')]);
 const acquisition = state['Plan source acquisition'];
 assert.deepEqual(acquisition.requests, []);
 const result = report(state, [acquisition]);
 assert.equal(result.source.verified_blobs, 0);
 assert.equal(result.status, 'STATIC_FINDINGS');
 assert.deepEqual(result.static_check_summary.finding_checks, ['supabase_migrations']);
});

test('an unsupported project with no executed static checks stays untested', () => {
 const state = plan([entry('README.md')]);
 const result = report(state, [state['Plan source acquisition']]);
 assert.equal(result.status, 'NOT_TESTED');
 assert.equal(state['Verify and issue scoped report'].status, 'NOT_TESTED');
 assert.equal(result.component_coverage.status, 'REVIEW_REQUIRED');
 assert.equal(result.release_authorized, false);
});

test('an oversized Python document remains explicitly incomplete', () => {
 const state = plan([entry('requirements-big.txt', 'c'.repeat(40), 65537)]);
 const result = report(state, [state['Plan source acquisition']]);
 assert.equal(result.status, 'PARTIAL');
 assert.deepEqual(result.python_pin_check.omitted, ['requirements-big.txt']);
});

test('a missing or wrong observed blob cannot enter the static report', () => {
 const source = entry('requirements.txt');
 const state = plan([source]);
 assert.throws(() => report(state, []), /GIT_OBJECT_HASH_MISMATCH/);
 assert.throws(() => report(state, [{sha: source.sha, observed_sha: 'd'.repeat(40), body: 'example>=1'}]), /GIT_OBJECT_HASH_MISMATCH/);
});

test('ordinary npm reports retain exact parity and the OSV positive control', () => {
 const manifest = entry('package.json');
 const lock = entry('package-lock.json', 'd'.repeat(40));
 const state = plan([manifest, lock]);
 const result = report(state, [
  {sha: manifest.sha, observed_sha: manifest.sha, body: '{"dependencies":{"example":"1.2.3"}}'},
  {sha: lock.sha, observed_sha: lock.sha, body: JSON.stringify({lockfileVersion: 3, packages: {
   '': {dependencies: {example: '1.2.3'}}, 'node_modules/example': {
    version: '1.2.3', resolved: 'https://registry.npmjs.org/example/-/example-1.2.3.tgz',
   },
  }})},
 ], {statusCode: 200, body: {results: [{vulns: [{id: 'GHSA-35jh-r3h4-6jhm', modified: '2025-01-01'}]}, {}]}});
 assert.equal(state['Plan public npm advisory queries'].request.queries.length, 2);
 assert.equal(result.status, 'SCOPED_STATIC_CHECKS_COMPLETE');
 assert.equal(result.counts.pass, 1);
 assert.equal(result.advisory_scan.completed, 1);
});

test('the graph skips outbound requests only on the intended branch', () => {
 const edges = (name, index) => snapshot.connections[name].main[index].map(edge => edge.node);
 const requests = 'Any manifest blobs to fetch?';
 const queries = 'Any npm source for advisory lookup?';
 assert.deepEqual(edges('Plan source acquisition', 0), [requests]);
 assert.deepEqual(edges(requests, 0), ['Expand planned blobs']);
 assert.deepEqual(edges(requests, 1), ['Verify source and extract metadata']);
 assert.deepEqual(edges('Plan public npm advisory queries', 0), [queries]);
 assert.deepEqual(edges(queries, 0), ['Query live OSV advisories']);
 assert.deepEqual(edges(queries, 1), ['Verify advisory results and issue report']);
 assert.deepEqual(edges('Verify source and extract metadata', 1), ['Report source blocked']);
});
