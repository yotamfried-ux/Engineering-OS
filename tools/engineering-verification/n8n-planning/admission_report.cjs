'use strict';

function blockedAdmission(error, executionId, workflowId) {
 // Error shape may vary across n8n versions. Never reflect original input,
 // error stack, or partially populated source identity into the report.
 const candidates=[error?.message,error?.description,error?.error?.message,error?.error];
 const recognized=['REPOSITORY_INPUT_REQUIRED','REPOSITORY_NOT_ADMITTED_FOR_READ_ONLY_RESEARCH'];
 const reason=candidates.filter(x=>typeof x==='string').map(x=>x.split(/\s/)[0]).find(x=>recognized.includes(x))
             || 'ADMISSION_UNVERIFIED';
 return {
  schema:'eve-static-lane-v3',execution_id:executionId,workflow_id:workflowId,
  target:null,scope:'source admission only',status:'BLOCKED',reason_code:reason,
  source_acquisition_started:false,target_code_executed:false,
  planned_checks:[],checks_planned:false,decision:'NO_GO',
  native_execution:{status:'NOT_TESTED',submitted:false,cleanup_status:'NOT_APPLICABLE_NO_JOB'},
  execution_authorized:false,release_authorized:false,ai_calls:0,
 };
}
function nodeCode(){
 return 'const blockedAdmission=' + blockedAdmission.toString() +
        ';\nreturn [{json:blockedAdmission($input.first().json,$execution.id,$workflow.id)}];';
}
if(require.main===module)process.stdout.write(nodeCode());
module.exports={blockedAdmission,nodeCode};
