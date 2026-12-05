'use strict';
const { inspectPythonPins } = require('./python_pins.cjs');
const BASE = require('./autonomous-repository-lane-20261205.workflow.json');
function replaceOnce(s, needle, next) {
 if (s.split(needle).length!==2) throw new Error('NODE_BASE_DRIFT');
 return s.replace(needle,()=>next);
}
function build(base=BASE){
 const operations=[];
 function edit(name,transform){
  const node=base.nodes.find(n=>n.name===name);
  if(!node||typeof node.parameters?.jsCode!=='string')throw Error('NODE_BASE_DRIFT');
  operations.push({type:'updateNodeParameters',nodeName:name,parameters:{jsCode:transform(node.parameters.jsCode)}});
 }
 edit('Plan source acquisition', code => {
  code=replaceOnce(code,'const manifests=files.filter','const npm=files.filter');
  code=replaceOnce(code,"if(!manifests.length||manifests.length>16||manifests.some(e=>e.size>1048576))throw Error('MANIFEST_SCOPE_BLOCKED');",
   `if(!npm.length||npm.length>16||npm.some(e=>e.size>1048576))throw Error('MANIFEST_SCOPE_BLOCKED');
const pyCandidates=files.filter(e=>/(^|\\/)requirements(?:[-_.][A-Za-z0-9_.-]+)?\\.txt$/.test(e.path)&&!e.path.split('/').some(p=>['node_modules','vendor','dist','build','.venv','venv'].includes(p))).sort((a,b)=>a.path<b.path?-1:a.path>b.path?1:0);
const py=pyCandidates.filter(e=>e.size<=65536).slice(0,8), selected=new Set(py.map(p=>p.path));
const pythonOmitted=pyCandidates.filter(e=>!selected.has(e.path)).map(e=>e.path);
const manifests=[...npm,...py];`);
  return replaceOnce(code,'target:t,paths,manifests,requests:', 'target:t,paths,manifests,pythonOmitted,requests:');
 });
 edit('Verify source and extract metadata', code => {
  code=replaceOnce(code,'const docs=p.manifests.map(e=>{let value=null;try{value=JSON.parse(bySha.get(e.sha).body)}catch{}return {path:e.path,sha:e.sha,value};});',
   `const docs=p.manifests.map(e=>{
 const raw=bySha.get(e.sha).body;
 if(/\\.txt$/.test(e.path))return {path:e.path,sha:e.sha,text:raw};
 let value=null;try{value=JSON.parse(raw)}catch{}return {path:e.path,sha:e.sha,value};
});`);
  return replaceOnce(code,'scope:[],docs,integrity:', 'scope:[],docs,pythonOmitted:p.pythonOmitted,integrity:');
 });
 edit('Verify advisory results and issue report', code=>{
  code=replaceOnce(code,"return [{json:{...b,schema:'eve-static-lane-v2',scope:'npm root dependency parity and scoped known advisory lookup',",
  `const source=$('Verify source and extract metadata').first().json;
if(source.target.repository!==b.target.repository||source.target.commit!==b.target.commit||source.target.tree!==b.target.tree||!Array.isArray(source.pythonOmitted))throw Error('PYTHON_SOURCE_REPORT_IDENTITY');
const inspectPythonPins=${inspectPythonPins.toString()};
const python_pin_check=inspectPythonPins(source.docs.filter(x=>/\\.txt$/.test(x.path)),source.pythonOmitted);
return [{json:{...b,schema:'eve-static-lane-v3',scope:'npm root parity and advisory lookup; literal Python requirement declaration check',python_pin_check,`);
  return code;
 });
 return operations;
}
if (require.main===module) console.log(JSON.stringify(build()));
module.exports={build};
