'use strict';

// Reconstruct canonical Git SHA-1 trees from one complete recursive listing.
// Tree data binds names, modes, object kinds and OIDs, not provider size fields.
function treePreimages(listing,expectedRoot){
 const digest=/^[a-f0-9]{40}$/;
 if(typeof expectedRoot!=='string'||!digest.test(expectedRoot)||listing?.sha!==expectedRoot||
    listing.truncated!==false||!Array.isArray(listing.tree)||!listing.tree.length||listing.tree.length>20000)
  throw Error('TREE_INCOMPLETE');
 const parents=new Map([['',{expected:expectedRoot,children:[]}]]), used=new Set(), rows=[];
 for(const row of listing.tree){
  if(!row||typeof row.path!=='string'||typeof row.sha!=='string'||!digest.test(row.sha)||
     /[\x00-\x1f\x7f\\]/.test(row.path)||used.has(row.path)||Buffer.byteLength(row.path)>1024||
     Buffer.from(row.path).toString('utf8')!==row.path)
   throw Error('TREE_ENTRY_INVALID');
  const parts=row.path.split('/');
  if(parts.length>32||parts.some(c=>!c||c==='.'||c==='..'||c.toLowerCase()==='.git'))throw Error('TREE_ENTRY_INVALID');
  const dir=parts.slice(0,-1).join('/'),name=parts[parts.length-1], isTree=row.type==='tree';
  if(isTree&&row.mode==='040000'){
   parents.set(row.path,{expected:row.sha,children:[]});
   if(parents.size>512)throw Error('GIT_TREE_LIMIT');
  }else if(row.type!=='blob'||!['100644','100755'].includes(row.mode)){
   throw Error('TREE_ENTRY_UNSUPPORTED');
  }
  used.add(row.path);
  const mode=isTree?'40000':row.mode;
  rows.push({dir, order:Buffer.from(name+(isTree?'/':'')),
   bytes:Buffer.concat([Buffer.from(mode+' '+name+'\u0000'),Buffer.from(row.sha,'hex')])});
 }
 for(const entry of rows){
  const parent=parents.get(entry.dir);
  if(!parent)throw Error('GIT_TREE_PARENT_UNDECLARED');
  parent.children.push(entry);
 }
 let total=0;
 const result=[];
 for(const path of [...parents.keys()].sort()){
  const {expected,children}=parents.get(path);
  children.sort((a,b)=>Buffer.compare(a.order,b.order));
  const data=Buffer.concat(children.map(c=>c.bytes));
  const raw=Buffer.concat([Buffer.from('tree '+data.length+'\u0000'),data]);
  total+=raw.length;
  if(total>2*1024*1024)throw Error('GIT_TREE_LIMIT');
  result.push({path,expected,raw});
 }
 return result;
}

function verifyTreeObservations(expectedRows,actualRows,expectedRoot){
 if(!Array.isArray(expectedRows)||!expectedRows.length||!Array.isArray(actualRows)||
    expectedRows.length!==actualRows.length)throw Error('GIT_TREE_HASH_MISMATCH');
 const byPath=new Map(actualRows.map(r=>[r.path,r]));
 if(byPath.size!==expectedRows.length||byPath.get('')?.observed!==expectedRoot||
    expectedRows.some(r=>{
     const found=byPath.get(r.path);
     return found?.expected!==r.expected||found?.observed!==r.expected;
    }))throw Error('GIT_TREE_HASH_MISMATCH');
 return byPath.size;
}
module.exports={treePreimages,verifyTreeObservations};
