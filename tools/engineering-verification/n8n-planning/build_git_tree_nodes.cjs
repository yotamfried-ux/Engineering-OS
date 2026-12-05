'use strict';
const {treePreimages,verifyTreeObservations}=require('./git_tree_bytes.cjs');
const base=require('./autonomous-repository-lane-migration-filenames.workflow.json');
const PREP='Build canonical Git tree bytes', HASH='Hash canonical Git trees', VERIFY='Verify native tree hashes';
function build(snapshot=base){
 const t='Report source blocked';
 const code=(name,pos,jsCode)=>({type:'addNode',node:{name,type:'n8n-nodes-base.code',typeVersion:2,
  position:pos,parameters:{jsCode}}});
 const edge=(source,target,sourceIndex=0)=>({type:'addConnection',source,target,sourceIndex,targetIndex:0});
 const nodeCode=name=>snapshot.nodes.find(n=>n.name===name)?.parameters?.jsCode;
 const edit=(name,src,dst)=>{
  const code=nodeCode(name);
  if(typeof code!=='string'||code.split(src).length!==2)throw Error('NODE_BASE_DRIFT');
  return {type:'updateNodeParameters',nodeName:name,parameters:{jsCode:code.replace(src,()=>dst)}};
 };
 const plan='Plan source acquisition', extract='Verify source and extract metadata';
 return [
  code(PREP,[975,350],`const treePreimages=${treePreimages.toString()};
const http=$input.first().json;
if(http.statusCode!==200)throw Error('TREE_READ_UNAVAILABLE');
const root=$('Admit repository').first().json.target.tree;
return treePreimages(http.body,root).map(({path,expected,raw})=>({json:{path,expected},
 binary:{tree_bytes:{data:raw.toString('base64'),mimeType:'application/octet-stream'}}}));`),
  {type:'addNode',node:{name:HASH,type:'n8n-nodes-base.crypto',typeVersion:1,position:[1170,350],
   parameters:{action:'hash',type:'SHA1',binaryData:true,binaryPropertyName:'tree_bytes',
    dataPropertyName:'observed',encoding:'hex'}}},
  code(VERIFY,[1360,350],`const verifyTreeObservations=${verifyTreeObservations.toString()};
const originals=$('Fetch exact tree').first().json;
const expected=$('${PREP}').all().map(i=>i.json);
const count=verifyTreeObservations(expected,$input.all().map(i=>i.json),$('Admit repository').first().json.target.tree);
return [{json:{statusCode:originals.statusCode,body:originals.body,tree_verified_objects:count}}];`),
  {type:'removeConnection',source:'Fetch exact tree',target:plan,sourceIndex:0,targetIndex:0},
  edge('Fetch exact tree',PREP),edge(PREP,HASH),edge(HASH,VERIFY),edge(VERIFY,plan),
  ...[PREP,VERIFY].flatMap(nodeName=>[
   {type:'setNodeSettings',nodeName,settings:{onError:'continueErrorOutput'}},
   edge(nodeName,t,1)]),
  {type:'setNodeSettings',nodeName:HASH,settings:{onError:'continueRegularOutput'}},
  edit(plan,"const seen=new Set(),files=[];",
   "if(!Number.isSafeInteger(r.tree_verified_objects)||r.tree_verified_objects<1)throw Error('GIT_TREE_HASH_MISMATCH');\nconst seen=new Set(),files=[];"),
  edit(plan,"target:t,paths,manifests,pythonOmitted,requests:",
   "target:t,paths,manifests,pythonOmitted,treeVerifiedObjects:r.tree_verified_objects,requests:"),
  edit(extract,"provider_tree_identity:'HTTPS provider response, not independently rehashed'",
   "provider_tree_identity:'Native SHA-1 rehash of all trees from provider listing; no independent custody',tree_objects_rehashed:p.treeVerifiedObjects"),
  edit("Verify and issue scoped report","tree identity from GitHub provider; blob SHA-1 recomputed",
   "tree identity and selected blobs rehashed by n8n; not independent custody"),
  edit(t,"BLOB_IDENTITY_BLOCKED:'blob',BLOB_BYTES_BLOCKED:'blob',",
   "GIT_TREE_HASH_MISMATCH:'tree_integrity',GIT_TREE_PARENT_UNDECLARED:'tree_integrity',GIT_TREE_LIMIT:'tree',BLOB_IDENTITY_BLOCKED:'blob',BLOB_BYTES_BLOCKED:'blob',")
 ];
}
if(require.main===module)console.log(JSON.stringify(build()));
module.exports={build};
