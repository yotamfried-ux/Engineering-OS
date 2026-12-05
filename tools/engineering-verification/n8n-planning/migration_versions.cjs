'use strict';

// Source filename check against the documented unique timestamp requirement.
// It does not simulate the CLI, inspect SQL, or query migration history.
function inspectMigrationVersions(paths){
 const report={scope:'exact numeric filename prefix uniqueness per Supabase migrations directory',
  status:'NOT_TESTED',coverage:'NOT_TESTED',applicable_files:0,directories:[],
  duplicate_versions:[],unrecognized_paths:[],database_execution:'NOT_TESTED'};
 if(!Array.isArray(paths)||paths.length>20000||paths.some(p=>typeof p!=='string')){
  report.status='BLOCKED';report.coverage='BLOCKED';return report;
 }
 const groups=new Map();
 for(const p of paths){
  if(p.split('/').some(s=>['vendor','node_modules','.venv','dist','build'].includes(s)))continue;
  const loc=p.match(/^((?:[^/]+\/)*supabase\/migrations\/)([^/]+\.sql)$/);
  if(!loc)continue;
  report.applicable_files++;
  const match=loc[2].match(/^([0-9]{1,32})_[^/]+\.sql$/);
  if(!match){report.unrecognized_paths.push(p);continue;}
  if(!groups.has(loc[1]))groups.set(loc[1],new Map());
  const versions=groups.get(loc[1]);
  if(!versions.has(match[1]))versions.set(match[1],[]);
  versions.get(match[1]).push(p);
 }
 if(!report.applicable_files)return report;
 report.coverage=report.unrecognized_paths.length?'PARTIAL':'SCOPED_COMPLETE';
 report.unrecognized_paths.sort();
 report.directories=[...groups.keys()].sort();
 for(const directory of report.directories){
  for(const [version,paths] of [...groups.get(directory).entries()].sort()){
   if(paths.length>1)report.duplicate_versions.push({directory,version,paths:paths.sort()});
  }
 }
 report.status=report.duplicate_versions.length?'STATIC_FINDINGS':report.coverage==='PARTIAL'?'PARTIAL':'STATIC_PASS';
 return report;
}
module.exports={inspectMigrationVersions};
