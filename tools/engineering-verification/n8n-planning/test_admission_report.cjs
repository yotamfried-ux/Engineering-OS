'use strict';
const assert=require('node:assert/strict');
const test=require('node:test');
const {nodeCode}=require('./admission_report.cjs');
const run=json=>new Function('$input','$execution','$workflow',nodeCode())(
 {first:()=>({json})},{id:'test-run'},{id:'test-workflow'})[0].json;
test('blocked admission is typed and never implies acquisition or execution',()=>{
 const r=run({error:'REPOSITORY_NOT_ADMITTED_FOR_READ_ONLY_RESEARCH [line 9]'});
 assert.equal(r.reason_code,'REPOSITORY_NOT_ADMITTED_FOR_READ_ONLY_RESEARCH');
 assert.equal(r.status,'BLOCKED');
 assert.equal(r.source_acquisition_started,false);
 assert.equal(r.native_execution.submitted,false);
 assert.equal(r.release_authorized,false);
 assert.equal(r.checks_planned,false);
});
test('nested n8n error and unknown diagnostic are handled without reflection',()=>{
 assert.equal(run({error:{message:'REPOSITORY_INPUT_REQUIRED [line 6]'}}).reason_code,'REPOSITORY_INPUT_REQUIRED');
 const r=run({error:{message:'Unclassified test only',private:'diagnostic marker'},user_input:'raw marker'});
 assert.equal(r.reason_code,'ADMISSION_UNVERIFIED');
 assert.doesNotMatch(JSON.stringify(r),/marker|Unclassified/);
});
