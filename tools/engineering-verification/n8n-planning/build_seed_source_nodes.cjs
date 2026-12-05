'use strict';
const {inspectSeedSource}=require('./seed_source.cjs');
const base=require('./autonomous-repository-lane-native-tree.workflow.json');
function build(snapshot=base){
 const op=[];
 function edit(nodeName, pairs){
  let jsCode=snapshot.nodes.find(n=>n.name===nodeName)?.parameters?.jsCode;
  for(const [from,to] of pairs){
   if(typeof jsCode!=='string'||jsCode.split(from).length!==2)throw Error('NODE_BASE_DRIFT');
   jsCode=jsCode.replace(from,()=>to);
  }
  op.push({type:'updateNodeParameters',nodeName,parameters:{jsCode}});
 }
 edit('Plan source acquisition',[
  ['const manifests=[...npm,...py];',
   `const configCandidates=files.filter(e=>/(^|\\/)supabase\\/config\\.toml$/.test(e.path)&&!e.path.split('/').some(p=>['node_modules','vendor','dist','build','.venv','venv'].includes(p))).sort((a,b)=>a.path<b.path?-1:a.path>b.path?1:0);
const configs=configCandidates.filter(e=>e.size<=65536).slice(0,4),configPaths=new Set(configs.map(e=>e.path));
const seedConfigOmitted=configCandidates.filter(e=>!configPaths.has(e.path)).map(e=>e.path);
const manifests=[...npm,...py,...configs];`],
  ['pythonOmitted,treeVerifiedObjects:', 'pythonOmitted,seedConfigOmitted,treeVerifiedObjects:']
 ]);
 edit('Verify source and extract metadata',[
  ["if(/\\.txt$/.test(e.path))return {path:e.path,sha:e.sha,text:raw};",
   "if(/\\.(?:txt|toml)$/.test(e.path))return {path:e.path,sha:e.sha,text:raw};"],
  ['pythonOmitted:p.pythonOmitted,integrity:', 'pythonOmitted:p.pythonOmitted,seedConfigOmitted:p.seedConfigOmitted,integrity:']
 ]);
 edit('Verify advisory results and issue report',[
  ['return [{json:{...b,migration_version_check,',
   `const seed_source_check=(${inspectSeedSource.toString()})(source.docs.filter(d=>/(^|\\/)supabase\\/config\\.toml$/.test(d.path)),source.input.paths,source.seedConfigOmitted);
return [{json:{...b,migration_version_check,seed_source_check,`],
  ["Supabase migration version filenames'", "Supabase migration filenames and explicit seed references'"],
  ["migration_version_check.status==='STATIC_FINDINGS'?", "migration_version_check.status==='STATIC_FINDINGS'||seed_source_check.status==='STATIC_FINDINGS'?"]
 ]);
 return op;
}
module.exports={build};
if(require.main===module)console.log(JSON.stringify(build()));
