'use strict';

const base = require('./autonomous-repository-lane-component-coverage.workflow.json');

function summarizeStaticChecks(npmCounts, advisories, python, migrations, seed, inventory) {
 const checks = {
  npm_lock_root: {
   status: npmCounts.blocked ? 'PARTIAL' : 'STATIC_PASS',
   hasFindings: npmCounts.fail > 0,
  },
  npm_advisories: {
   status: advisories.status,
   hasFindings: advisories.findings.length > 0,
  },
  python_pins: {
   status: python.status,
   hasFindings: python.files.some(file => file.counts.unpinned > 0),
  },
  supabase_migrations: {
   status: migrations.coverage === 'PARTIAL' ? 'PARTIAL' : migrations.status,
   hasFindings: migrations.duplicate_versions.length > 0,
  },
  supabase_seed: {
   status: seed.omitted.length || seed.configs.some(config => config.coverage === 'PARTIAL') ? 'PARTIAL' : seed.status,
   hasFindings: seed.configs.some(config => config.missing.length > 0),
  },
  component_inventory: { status: inventory.status, hasFindings: false },
 };
 const entries = Object.entries(checks);
 const namesMatching = predicate => entries.filter(([, check]) => predicate(check)).map(([name]) => name);
 const finding_checks = namesMatching(check => check.hasFindings);
 const incomplete_checks = namesMatching(check => ['BLOCKED', 'PARTIAL'].includes(check.status));
 const untested_checks = namesMatching(check => check.status === 'NOT_TESTED');
 let status = 'SCOPED_STATIC_CHECKS_COMPLETE';
 if (finding_checks.length) status = 'STATIC_FINDINGS';
 else if (entries.some(([, check]) => check.status === 'BLOCKED')) status = 'BLOCKED';
 else if (incomplete_checks.length) status = 'PARTIAL';
 return { status, finding_checks, incomplete_checks, untested_checks };
}

function build(snapshot = base) {
 const nodeName = 'Verify advisory results and issue report';
 const source = snapshot.nodes.find(node => node.name === nodeName)?.parameters?.jsCode;
 const start = 'return [{json:{...b,migration_version_check,seed_source_check,component_coverage,';
 const end = ',advisory_scan:result';
 if (typeof source !== 'string' || source.split(start).length !== 2 || source.split(end).length !== 2) {
  throw Error('NODE_BASE_DRIFT');
 }
 const [before, report] = source.split(start);
 const [, after] = report.split(end);
 const jsCode = `${before}const { status, ...static_check_summary } = (${summarizeStaticChecks.toString()})(
 b.counts, result, python_pin_check, migration_version_check, seed_source_check, component_coverage,
);
${start}schema:'eve-static-lane-v3',scope:'npm root parity and advisory lookup; literal Python requirements; Supabase migration filenames and explicit seed references',python_pin_check,status,static_check_summary${end}${after}`
  .replace("b.limitations.filter(x=>!x.startsWith('not a dependency vulnerability'))",
   "b.limitations.filter(x=>!x.startsWith('not a dependency vulnerability')&&!x.startsWith('runtime, browser, DB'))")
  .replace("'no install check; advisory lookup limited to eligible canonical public npm lock entries'",
   "'no install check; advisory lookup limited to eligible canonical public npm lock entries', 'runtime, browser, database and other planned checks remain untested'");
 return { type: 'updateNodeParameters', nodeName, parameters: { jsCode } };
}

module.exports = { build };
if (require.main === module) console.log(JSON.stringify(build()));
