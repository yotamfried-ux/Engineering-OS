'use strict';
const assert=require('node:assert/strict');
const test=require('node:test');
const {sourceBlocked,nodeCode}=require('./source_terminal.cjs');
const target={repository:'org/repo',commit:'a'.repeat(40),tree:'b'.repeat(40)};
for(const [reason,stage] of [
 ['COMMIT_IDENTITY_BLOCKED','commit'],['TREE_INCOMPLETE','tree'],['TREE_ENTRY_UNSUPPORTED','tree'],
 ['MANIFEST_SCOPE_BLOCKED','manifest_scope'],['BLOB_RESPONSE_BLOCKED','blob'],
 ['BLOB_COUNT_MISMATCH','blob'],['GIT_OBJECT_HASH_MISMATCH','blob_integrity']
]){
 test(reason+' terminal is fail closed',()=>{
  const p=sourceBlocked(target,{error:reason+' [line 1]'},'1','w');
  assert.equal(p.source_stage,stage);
  assert.equal(p.reason_code,reason);
  assert.equal(p.status,'BLOCKED');
  assert.equal(p.source_acquisition_complete,false);
  assert.deepEqual(p.planned_checks,[]);
  assert.equal(p.target_code_executed,false);
  assert.equal(p.native_execution.submitted,false);
  assert.equal(p.release_authorized,false);
 });
}
test('generated node redacts unknown diagnostic and cannot take identity from error',()=>{
 const run=new Function('$input','$','$execution','$workflow',nodeCode());
 const error={error:{message:'unexpected',request:'private tester detail'},target:{repository:'poisoned'}};
 const p=run({first:()=>({json:error})},()=>({first:()=>({json:{target}})}),{id:'1'},{id:'w'})[0].json;
 assert.equal(p.reason_code,'SOURCE_ACQUISITION_UNVERIFIED');
 assert.deepEqual(p.target,target);
 assert.doesNotMatch(JSON.stringify(p),/private|poisoned|unexpected/);
});
