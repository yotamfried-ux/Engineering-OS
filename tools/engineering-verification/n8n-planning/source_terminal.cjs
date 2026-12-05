'use strict';
function sourceBlocked(target,error,executionId,workflowId){
 const known={COMMIT_IDENTITY_BLOCKED:'commit',COMMIT_READ_UNAVAILABLE:'commit',TREE_READ_UNAVAILABLE:'tree',TREE_INCOMPLETE:'tree',TREE_ENTRY_INVALID:'tree',
  TREE_ENTRY_UNSUPPORTED:'tree',MANIFEST_SCOPE_BLOCKED:'manifest_scope',BLOB_COUNT_MISMATCH:'blob',BLOB_READ_UNAVAILABLE:'blob',
  BLOB_RESPONSE_BLOCKED:'blob',BLOB_IDENTITY_BLOCKED:'blob',BLOB_BYTES_BLOCKED:'blob',
  GIT_OBJECT_HASH_MISMATCH:'blob_integrity'};
 const candidates=[error?.message,error?.description,error?.error?.message,error?.error];
 const reason=candidates.filter(x=>typeof x==='string').map(x=>x.split(/\s/)[0]).find(x=>Object.hasOwn(known,x))
   || 'SOURCE_ACQUISITION_UNVERIFIED';
 const safe=typeof target?.repository==='string'&&/^[A-Za-z0-9_-]+\/[A-Za-z0-9_.-]+$/.test(target.repository)
  && /^[a-f0-9]{40}$/.test(target.commit)&&/^[a-f0-9]{40}$/.test(target.tree);
 return {schema:'eve-static-lane-v3',execution_id:executionId,workflow_id:workflowId,target:safe?
  {repository:target.repository,commit:target.commit,tree:target.tree}:null,
  scope:'source acquisition only',status:'BLOCKED',reason_code:reason,source_stage:known[reason]??'unknown',
  source_acquisition_complete:false,checks_planned:false,checks:[],planned_checks:[],
  native_execution:{status:'NOT_TESTED',submitted:false,cleanup_status:'NOT_APPLICABLE_NO_JOB'},
  decision:'NO_GO',execution_authorized:false,release_authorized:false,target_code_executed:false,ai_calls:0};
}
function nodeCode(){return 'const sourceBlocked='+sourceBlocked.toString()+';\nreturn [{json:sourceBlocked($(\'Admit repository\').first().json.target,$input.first().json,$execution.id,$workflow.id)}];';}
module.exports={sourceBlocked,nodeCode};
if(require.main===module)process.stdout.write(nodeCode());
