'use strict';
const BASE=require('./autonomous-repository-lane-source-terminal.workflow.json');
const {inspectMigrationVersions}=require('./migration_versions.cjs');
function build(base=BASE){
 const nodeName='Verify advisory results and issue report';
 const ns=base.nodes.filter(n=>n.name===nodeName);
 if(ns.length!==1)throw Error('NODE_BASE_DRIFT');
 let jsCode=ns[0].parameters.jsCode;
 function edit(ex,sub){
  if(jsCode.split(ex).length!==2)throw Error('NODE_BASE_DRIFT');
  jsCode=jsCode.replace(ex,()=>sub);
 }
 edit('return [{json:{...b,schema:', 'const migration_version_check=('+inspectMigrationVersions.toString()+')(source.input?.paths);\nreturn [{json:{...b,migration_version_check,schema:');
 edit("literal Python requirement declaration check'", "literal Python requirements; Supabase migration version filenames'");
 edit("result.findings.length||b.counts.fail?", "result.findings.length||b.counts.fail||migration_version_check.status==='STATIC_FINDINGS'?");
 return {type:'updateNodeParameters',nodeName,parameters:{jsCode}};
}
if(require.main===module)console.log(JSON.stringify(build()));
module.exports={build};
