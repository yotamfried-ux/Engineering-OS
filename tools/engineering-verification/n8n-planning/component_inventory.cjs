'use strict';

// Candidate path and obligation accounting only. No application relationship,
// approved applicability, target execution, or release inference.
function componentInventory(paths, trusted){
 const result={schema_version:1,status:'BLOCKED',inventory_basis:'verified SHA-1 Git tree paths',
  relationship_scope:'repository paths only; no dependency or runtime topology inferred',
  counts:null,components:[],relations:[],unclassified_examples:[],excluded_by_marker:[],verified_obligations:0,target_status:'NOT_TESTED',
  required_obligation_denominator:null,release_authorized:false,
  limitations:['Marker-based discovery only; manual domain and architecture scope not established.',
   'Candidate obligations are not an approved or complete requirements denominator.',
   'No runtime evidence is credited by path assignment.']};
 if(trusted?.complete!==true||!Number.isSafeInteger(trusted.treeObjects)||trusted.treeObjects<1||
    !Array.isArray(paths)||paths.length<1||paths.length>20000||new Set(paths).size!==paths.length||
    paths.some(p=>typeof p!=='string'||p.length>1024||/[\x00-\x1f\x7f\\]/.test(p)||
      p.split('/').some(x=>!x||x==='.'||x==='..'||x.toLowerCase()==='.git'))){
  result.reason_code='INVENTORY_UNVERIFIED_OR_INVALID';return result;
 }
 const excluded=new Set(['node_modules','vendor','dist','build','.venv','venv','__pycache__']);
 const roots=new Map(),candidates=[],excludedBy=new Map();
 function add(root,kind,marker){
  if(!roots.has(root))roots.set(root,{root,markers:[],kinds:new Set(),tracked_files:0});
  const row=roots.get(root);row.kinds.add(kind);row.markers.push({kind,path:marker});
 }
 for(const p of [...paths].sort()){
  const parts=p.split('/'),name=parts[parts.length-1],parent=parts.slice(0,-1).join('/');
  const excludedMarker=parts.slice(0,-1).find(x=>excluded.has(x));
  if(excludedMarker){excludedBy.set(excludedMarker,(excludedBy.get(excludedMarker)??0)+1);continue;}
  candidates.push(p);
  if(name==='package.json')add(parent,'node',p);
  if(name==='pyproject.toml'||/^requirements(?:[-_.][A-Za-z0-9_.-]+)?\.txt$/.test(name))add(parent,'python',p);
  const other={ 'go.mod':'go','Cargo.toml':'rust','pom.xml':'java','build.gradle':'gradle',
   'build.gradle.kts':'gradle','Gemfile':'ruby','composer.json':'php' };
  if(Object.hasOwn(other,name))add(parent,other[name],p);
  const db=p.match(/^((?:[^/]+\/)*supabase)\/(?:config\.(?:toml|json)|migrations\/[^/]+\.sql)$/);
  if(db)add(db[1],'supabase',p);
  if(/^\.github\/workflows\/[^/]+\.ya?ml$/.test(p))add('.github/workflows','ci',p);
  if(/^Dockerfile(?:\.[A-Za-z0-9_.-]+)?$/.test(name)||/^(?:docker-)?compose\.ya?ml$/.test(name))
   add(parent,'container',p);
  if(roots.size>256){result.reason_code='COMPONENT_BOUND_EXCEEDED';return result;}
 }
 function closest(parts){
  for(let n=parts.length;n>=0;n--){
   const prefix=parts.slice(0,n).join('/');
   if(roots.has(prefix))return prefix;
  }
  return null;
 }
 let assigned=0;
 for(const p of candidates){
  const owner=closest(p.split('/').slice(0,-1));
  if(owner!==null){roots.get(owner).tracked_files++;assigned++;}
  else if(result.unclassified_examples.length<16)result.unclassified_examples.push(p);
 }
 const obligationsBy={
  node:['build','unit','dependencies'],python:['build','unit','dependencies'],
  go:['build','unit','dependencies'],rust:['build','unit','dependencies'],java:['build','unit','dependencies'],
  gradle:['build','unit','dependencies'],ruby:['build','unit','dependencies'],php:['build','unit','dependencies'],
  supabase:['migration','authorization','integration','recovery'],
  ci:['deployment','observability','recovery'],container:['build','container_security','deployment'],
 };
 const evidenceBy={
  build:['native-exit','pinned-toolchain'],unit:['native-exit','test-counts'],
  dependencies:['lock-identity','coverage-and-provenance'],migration:['native-exit','persisted-state-oracle'],
  authorization:['native-exit','independent-boundary-oracle'],integration:['native-exit','independent-result-oracle'],
  recovery:['observed-recovery','cleanup-proof'],deployment:['independent-environment-receipt'],
  observability:['observable-outcome','event-oracle'],container_security:['defined-policy','native-receipt'],
  domain_review:['independently-approved-domain-scope'],
 };
 for(const row of [...roots.values()].sort((a,b)=>a.root<b.root?-1:a.root>b.root?1:0)){
  const root=row.root||'.',kinds=[...row.kinds].sort(),checkKinds=new Map([['domain_review',[]]]);
  for(const kind of kinds){
   for(const check of obligationsBy[kind]){
    if(!checkKinds.has(check))checkKinds.set(check,[]);
    checkKinds.get(check).push(kind);
   }
  }
  const obligations=[...checkKinds.entries()].sort().map(([id,signals])=>({
   id,status:'NOT_TESTED',applicability:'CANDIDATE_REQUIRES_REVIEW',
   reason:signals.length?'Repository marker for '+signals.join(', '):'Independent domain and architecture scope not supplied.',
   required_evidence:evidenceBy[id],
  }));
  if(row.root){
   const parent=closest(row.root.split('/').slice(0,-1));
   if(parent!==null)result.relations.push({from:parent||'.',to:root,kind:'PATH_CONTAINS'});
  }
  result.components.push({root,kinds,tracked_files:row.tracked_files,markers:row.markers.slice(0,8),
   marker_count:row.markers.length,scope:'REVIEW_REQUIRED',obligations});
 }
 result.excluded_by_marker=[...excludedBy.entries()].sort().map(([marker,files])=>({marker,files}));
 result.status='REVIEW_REQUIRED';
 result.counts={tracked:paths.length,assigned,unclassified:candidates.length-assigned,
  excluded:paths.length-candidates.length,components:result.components.length,
  candidate_obligations:result.components.reduce((n,c)=>n+c.obligations.length,0)};
 return result;
}
module.exports={componentInventory};
