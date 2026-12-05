'use strict';
const assert=require('node:assert/strict');
const test=require('node:test');
const {componentInventory}=require('./component_inventory.cjs');
const run=(paths)=>componentInventory(paths,{complete:true,treeObjects:1});
test('nested monorepo assigns each tracked path once, preserves generated exclusions',()=>{
 const paths=['README.md','package.json','app/package.json','app/app.ts','app/db/supabase/migrations/001_init.sql',
 'app/vendor/x.js','tools/go.mod','tools/cli.go'];
 const r=run(paths);
 assert.deepEqual(r.counts,{tracked:8,assigned:7,unclassified:0,excluded:1,components:4,candidate_obligations:r.counts.candidate_obligations});
 assert.deepEqual(r.components.map(c=>[c.root,c.tracked_files]),[['.',2],['app',2],['app/db/supabase',1],['tools',2]]);
 assert.equal(r.components.find(x=>x.root==='tools').scope,'REVIEW_REQUIRED');
 assert.ok(r.relations.some(x=>x.from==='app'&&x.to==='app/db/supabase'&&x.kind==='PATH_CONTAINS'));
 assert.deepEqual(run([...paths].reverse()),r);
});
test('unrecognized inventory never yields fake coverage',()=>{
 const r=run(['design.md','src/example.cob','dist/known.js']);
 assert.equal(r.status,'REVIEW_REQUIRED');
 assert.deepEqual([r.counts.assigned,r.counts.unclassified,r.counts.excluded],[0,2,1]);
 assert.deepEqual(r.components,[]);
});
test('overlapping markers create one mixed component, not duplicate obligations',()=>{
 const r=run(['a/package.json','a/pyproject.toml','a/requirements-dev.txt','a/app.ts']);
 assert.equal(r.components.length,1);
 const c=r.components[0];
 assert.deepEqual(c.kinds,['node','python']);
 assert.equal(c.scope,'REVIEW_REQUIRED');
 assert.equal(new Set(c.obligations.map(o=>o.id)).size,c.obligations.length);
 assert.ok(c.obligations.every(o=>o.status==='NOT_TESTED'));
 assert.equal(r.verified_obligations,0);
});
test('path boundary, candidate gap and unsupported ladders are explicit',()=>{
 const r=run(['app/package.json','app/index.js','application/a.ts','.github/workflows/ci.yml']);
 assert.equal(r.counts.unclassified,1);
 assert.equal(r.components.find(c=>c.root==='app').tracked_files,2);
 assert.equal(r.relationship_scope,'repository paths only; no dependency or runtime topology inferred');
});
test('reject corrupt inventories and excess bounds without partial coverage credit',()=>{
 for(const paths of [['p','p'],['/bad'],['a/../x'],['x\u0000'],Array.from({length:257},(_,i)=>i+'/package.json')])
  assert.equal(run(paths).status,'BLOCKED');
 assert.equal(componentInventory(['x'],{complete:false,treeObjects:1}).status,'BLOCKED');
});
