'use strict';

// Offline reconciliation of the historical manual readback, not a receipt
// authority or a verifier for future runs.
const { readFileSync } = require('node:fs');
const { createHash } = require('node:crypto');
const { isDeepStrictEqual } = require('node:util');
const VERSION = 'bb49f312-7ed3-43a8-8596-2f40f8da5c7b';
const WORKFLOW = 'jXk2RwDgbKcmPbDD';
const REPORT_SHA256 = '7b13576306846fdcc011c2c77792209c0d77dd93fc7585b68c86690608b9cc99';
const GRAPH_SHA256 = '09bb79c2c410daab39cc85d07ba52911b0e3815cb2ce532ad45a2ca3410990a8';
const TARGET = {
  repository: 'yotamfried-ux/Video-editing-with-drone',
  commit: 'a4e513ef04bc90210ecd2aa4010c7241200fdd28',
  tree: '4d483be36420de3e63fee56acfafddfe87d05ab9',
};
const sha256 = x => createHash('sha256').update(x).digest('hex');
function canonical(x) {
  if (Array.isArray(x)) return x.map(canonical);
  if (x && typeof x === 'object') {
    return Object.fromEntries(Object.keys(x).sort().map(k => [k, canonical(x[k])]));
  }
  return x;
}
function requireMatch(condition, reason) {
  if (!condition) throw Error('BASELINE_' + reason);
}
function validateBaseline({ graph, readback, baselineBytes }) {
  requireMatch(Buffer.isBuffer(baselineBytes) && sha256(baselineBytes) === REPORT_SHA256, 'ARCHIVE_BYTES');
  requireMatch(graph?.id === WORKFLOW && graph.versionId === VERSION && graph.active === false, 'GRAPH_IDENTITY');
  requireMatch(sha256(JSON.stringify(canonical(graph))) === GRAPH_SHA256, 'GRAPH_CONTENT');
  requireMatch(readback?.workflow_id === WORKFLOW && readback.version_id === VERSION, 'READBACK_VERSION');
  const archive = JSON.parse(baselineBytes);
  const { execution, report } = readback;
  requireMatch(execution?.id === '68936' && execution.workflowId === WORKFLOW &&
    execution.mode === 'manual' && execution.status === 'success' &&
    isDeepStrictEqual(execution, archive.readback_execution), 'EXECUTION_IDENTITY');
  requireMatch(isDeepStrictEqual(report?.target, TARGET), 'TARGET_IDENTITY');
  requireMatch(isDeepStrictEqual(report, archive.report), 'REPORT_CONTENT');
  requireMatch(report.target_code_executed === false && report.execution_authorized === false &&
    report.release_authorized === false && report.decision === 'NO_GO' &&
    report.ai_calls === 0 && report.planned_checks.length === 21 &&
    report.planned_checks.every(x => x.status === 'NOT_TESTED'), 'SCOPE');
  return {
    workflow_id: WORKFLOW, version_id: VERSION, execution_id: execution.id,
    target: { ...TARGET }, graph_canonical_sha256: GRAPH_SHA256, baseline_bytes_sha256: REPORT_SHA256,
    static_pass: report.counts.pass, advisory_status: report.advisory_scan.status,
    planned_not_tested: report.planned_checks.length,
    target_code_executed: false, independent_signed_runner_receipt: false,
    release_authorized: false, decision: 'NO_GO',
  };
}
module.exports = { validateBaseline };

if (require.main === module) {
  const [graphPath, readbackPath] = process.argv.slice(2);
  if (!graphPath || !readbackPath || process.argv.length !== 4) {
    console.error('Usage: node verify_baseline.cjs GRAPH.json N8N_READBACK.json');
    process.exitCode = 2;
  } else {
    try {
      const result = validateBaseline({
        graph: JSON.parse(readFileSync(graphPath)),
        readback: JSON.parse(readFileSync(readbackPath)),
        baselineBytes: readFileSync(__dirname + '/../evidence/sportreel-baseline-68936.json'),
      });
      console.log(JSON.stringify(result, null, 2));
    } catch (e) {
      console.error(e.message);
      process.exitCode = 1;
    }
  }
}
