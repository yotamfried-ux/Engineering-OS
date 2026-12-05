'use strict';

const base = require('./autonomous-repository-lane-static-report.workflow.json');

function replaceOnce(code, old, replacement) {
 if (typeof code !== 'string' || code.split(old).length !== 2) throw Error('NODE_BASE_DRIFT: ' + old);
 return code.replace(old, () => replacement);
}

function build(snapshot = base) {
 function code(name) {
  return snapshot.nodes.find(node => node.name === name)?.parameters?.jsCode;
 }
 function update(nodeName, jsCode) {
  return {type: 'updateNodeParameters', nodeName, parameters: {jsCode}};
 }
 function branch(name, id, position, leftValue) {
  return {
   type: 'addNode',
   node: {
    name, id, position, type: 'n8n-nodes-base.if', typeVersion: 2.2,
    parameters: {
     conditions: {
      options: {caseSensitive: true, leftValue: '', typeValidation: 'strict', version: 2},
      conditions: [{id, leftValue, rightValue: '', operator: {type: 'boolean', operation: 'true', singleValue: true}}],
      combinator: 'and',
     },
     options: {},
    },
   },
  };
 }
 function connect(source, target, sourceIndex = 0) {
  return {type: 'addConnection', source, target, sourceIndex, targetIndex: 0, connectionType: 'main'};
 }

 const acquisition = 'Plan source acquisition';
 const verifySource = 'Verify source and extract metadata';
 const verifyParity = 'Verify and issue scoped report';
 const advisoryPlan = 'Plan public npm advisory queries';
 const advisoryQuery = 'Query live OSV advisories';
 const terminal = 'Verify advisory results and issue report';
 const hasBlobs = 'Any manifest blobs to fetch?';
 const hasQuery = 'Any npm source for advisory lookup?';

 const sourcePlan = replaceOnce(code(acquisition), 'if(!npm.length||npm.length>16', 'if(npm.length>16');
 const verifiedSource = replaceOnce(code(verifySource),
  "const p=$('Plan source acquisition').first().json, rows=$input.all().map(i=>i.json),bySha=new Map(rows.map(r=>[r.sha,r]));",
  `const p=$('Plan source acquisition').first().json, incoming=$input.all().map(i=>i.json);
if(!p.requests.length&&(incoming.length!==1||!Array.isArray(incoming[0].requests)||incoming[0].requests.length||
   p.manifests.length||incoming[0].target?.commit!==p.target.commit||incoming[0].target?.tree!==p.target.tree))
 throw Error('GIT_OBJECT_HASH_MISMATCH');
const rows=p.requests.length?incoming:[], bySha=new Map(rows.map(r=>[r.sha,r]));`);
 let parity = replaceOnce(code(verifyParity), 'r.checks.length!==source.length||!source.length', 'r.checks.length!==source.length');
 parity = replaceOnce(parity, "status:counts.fail?'STATIC_FINDINGS':",
  "status:!verified.length?'NOT_TESTED':counts.fail?'STATIC_FINDINGS':");
 let advisories = replaceOnce(code(advisoryPlan),
  'base.target.commit!==src.target.commit||!base.planned_checks.some',
  'base.target.commit!==src.target.commit||base.target.tree!==src.target.tree||!base.planned_checks.some');
 advisories = replaceOnce(advisories, 'const map=new Map(),excluded=[],locks=[];',
  `if(!src.docs.some(d=>/(^|\\/)package(-lock)?\\.json$/.test(d.path)))
 return [{json:{target:base.target,request:null}}];
const map=new Map(),excluded=[],locks=[];`);
 let finalReport = replaceOnce(code(terminal),
  "status: npmCounts.blocked ? 'PARTIAL' : 'STATIC_PASS',",
  "status: npmCounts.blocked ? 'PARTIAL' : npmCounts.fail || npmCounts.pass ? 'SCOPED_COMPLETE' : 'NOT_TESTED',");
 finalReport = replaceOnce(finalReport, "else if (incomplete_checks.length) status = 'PARTIAL';",
  `else if (incomplete_checks.length) status = 'PARTIAL';
 else if (entries.every(([name, check]) => name === 'component_inventory' || check.status === 'NOT_TESTED')) status = 'NOT_TESTED';`);
 finalReport = replaceOnce(finalReport,
  'if(r.statusCode!==200||!Array.isArray(rows)',
  `if(p.request===null)result={status:'NOT_TESTED',reason:'no npm manifest or lock selected',queried:0,completed:0,findings:[]};
else if(r.statusCode!==200||!Array.isArray(rows)`);

 // Source verification now has separate inbound paths for selected and empty blob sets.
 const nodeGroups = snapshot.nodeGroups
  .filter(group => group.name !== 'Rehash source')
  .map(group => group.name === 'Read-only advisory report'
   ? {...group, nodeNames: [advisoryPlan, hasQuery, advisoryQuery, terminal]}
   : group);

 return [
  update(acquisition, sourcePlan), update(verifySource, verifiedSource), update(verifyParity, parity),
  update(advisoryPlan, advisories), update(terminal, finalReport),
  branch(hasBlobs, 'cce2faad-a574-45fb-955c-9752bb096891', [1232, -180], '={{ $json.requests.length > 0 }}'),
  {type: 'removeConnection', source: acquisition, target: 'Expand planned blobs', sourceIndex: 0, targetIndex: 0, connectionType: 'main'},
  connect(acquisition, hasBlobs), connect(hasBlobs, 'Expand planned blobs'), connect(hasBlobs, verifySource, 1),
  branch(hasQuery, 'bcde6535-a5a4-4fd4-a42b-79bee47a2db5', [3472, -180], '={{ $json.request !== null }}'),
  {type: 'removeConnection', source: advisoryPlan, target: advisoryQuery, sourceIndex: 0, targetIndex: 0, connectionType: 'main'},
  connect(advisoryPlan, hasQuery), connect(hasQuery, advisoryQuery), connect(hasQuery, terminal, 1),
  {type: 'setNodeGroups', nodeGroups},
 ];
}

module.exports = { build };
if (require.main === module) console.log(JSON.stringify(build()));
