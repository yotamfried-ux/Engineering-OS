'use strict';
const assert=require('node:assert/strict');
const {test}=require('node:test');
const crypto=require('node:crypto');
const {spawnSync}=require('node:child_process');
const {mkdtempSync,mkdirSync,chmodSync,writeFileSync,rmSync}=require('node:fs');
const {tmpdir}=require('node:os');
const {join}=require('node:path');
const {treePreimages, verifyTreeObservations}=require('./git_tree_bytes.cjs');

function repo(f){
 const dir=mkdtempSync(join(tmpdir(),'eve-git-tree-'));
 const git=(...args)=>{
  const r=spawnSync('git',args,{cwd:dir,encoding:null});
  assert.equal(r.status,0,r.stderr?.toString());
  return r.stdout;
 };
 try{
  git('init','-q','--object-format=sha1');
  mkdirSync(join(dir,'a/x'),{recursive:true});
  writeFileSync(join(dir,'a/x/é'), 'c');
  writeFileSync(join(dir,'a.c'), 'a');
  writeFileSync(join(dir,'a1'), 'b');
  chmodSync(join(dir,'a1'),0o755);
  git('add','.');
  const sha=git('write-tree').toString().trim();
  const tree=git('ls-tree','-z','-tr','-l',sha).toString().split('\u0000').filter(Boolean).map(l=>{
   const [meta,path]=l.split('\t'),[mode,type,id,size]=meta.trim().split(/\s+/);
   return {path,mode,type,sha:id,...(type==='blob'?{size:Number(size)}:{})};
  });
  return f({sha,truncated:false,tree},git);
 }finally{rmSync(dir,{recursive:true,force:true});}
}
const observed=p=>p.map(({path,expected,raw})=>({path,expected,observed:crypto.createHash('sha1').update(raw).digest('hex')}));
test('canonical reconstruction exactly equals real Git tree objects, independent of listing order',()=>{
 repo((r,git)=>{
  r.tree.reverse();
  const p=treePreimages(r,r.sha);
  assert.equal(p.length,3);
  for(const row of p){
   const raw=git('cat-file','tree',row.expected);
   assert.deepEqual(row.raw,Buffer.concat([Buffer.from('tree '+raw.length+'\u0000'),raw]));
  }
  assert.equal(verifyTreeObservations(p,observed(p),r.sha),3);
 });
});
for(const [name,mutate] of [
 ['changed blob identity',r=>{r.tree.find(x=>x.type==='blob').sha='a'.repeat(40);}],
 ['omitted nested child',r=>{r.tree=r.tree.filter(x=>x.path!=='a/x/é');}],
 ['changed tracked mode',r=>{r.tree.find(x=>x.path==='a1').mode='100644';}],
]){
 test(name+' fails even with unchanged outer tree SHA label',()=>repo(r=>{
  mutate(r);const p=treePreimages(r,r.sha);
  assert.throws(()=>verifyTreeObservations(p,observed(p),r.sha),/GIT_TREE_HASH_MISMATCH/);
 }));
}
test('undeclared parent, duplicate, unexpected mode and truncation block preimage',()=>repo(r=>{
 for(const corrupt of [
  x=>{x.tree=x.tree.filter(p=>p.path!=='a/x');}, x=>{x.tree.push(x.tree[0]);},
  x=>{x.tree[0].mode='120000';}, x=>{x.truncated=true;},
 ]){
  const x=structuredClone(r);corrupt(x);assert.throws(()=>treePreimages(x,r.sha),/GIT_TREE_|TREE_INCOMPLETE|TREE_ENTRY_/);
 }
}));
test('missing/duplicated native observation blocks',()=>repo(r=>{
 const p=treePreimages(r,r.sha),o=observed(p);
 assert.throws(()=>verifyTreeObservations(p,o.slice(1),r.sha),/GIT_TREE_HASH_MISMATCH/);
 o[1]=o[0];assert.throws(()=>verifyTreeObservations(p,o,r.sha),/GIT_TREE_HASH_MISMATCH/);
}));
