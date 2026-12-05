'use strict';
const { readFileSync } = require('node:fs');
const assert = require('node:assert/strict');
const { test } = require('node:test');
const { validateBaseline } = require('./verify_baseline.cjs');

const baseline = require('../evidence/sportreel-baseline-68936.json');
const graph = require('./autonomous-repository-lane-v2.workflow.json');
const fixture = () => ({
  graph: structuredClone(graph),
  readback: structuredClone({
    workflow_id: graph.id,
    version_id: graph.versionId,
    execution: baseline.readback_execution,
    report: baseline.report,
  }),
  baselineBytes: readFileSync(__dirname + '/../evidence/sportreel-baseline-68936.json'),
});

test('accepts exact historical static baseline without granting runtime credit', () => {
  assert.equal(validateBaseline(fixture()).decision, 'NO_GO');
});
for (const [name, mutate] of [
  ['wrong repository', x => { x.readback.report.target.repository = 'unapproved/example'; }],
  ['wrong commit', x => { x.readback.report.target.commit = '0'.repeat(40); }],
  ['wrong tree', x => { x.readback.report.target.tree = '0'.repeat(40); }],
  ['stale graph version', x => { x.graph.versionId = 'historical'; }],
  ['wrong readback graph version', x => { x.readback.version_id = 'historical'; }],
  ['missing execution', x => { delete x.readback.execution; }],
  ['wrong execution', x => { x.readback.execution.id = '68935'; }],
  ['changed graph with same version', x => { x.graph.nodes[0].parameters.responseData = 'changed'; }],
  ['accidental activation', x => { x.graph.active = true; }],
  ['missing checks', x => { x.readback.report.planned_checks.pop(); }],
  ['false runtime PASS', x => { x.readback.report.target_code_executed = true; }],
  ['tampered archive', x => { x.baselineBytes = Buffer.concat([x.baselineBytes, Buffer.of(32)]); }],
  ['missing archive', x => { delete x.baselineBytes; }],
]) {
  test('rejects ' + name, () => {
    const x = fixture();
    mutate(x);
    assert.throws(() => validateBaseline(x), /BASELINE_/);
  });
}
