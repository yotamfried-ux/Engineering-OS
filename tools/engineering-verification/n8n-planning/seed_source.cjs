'use strict';

// Bounded literal [db.seed] subset of TOML. Never starts Supabase or loads SQL.
// Broader config/defaults, glob resolution and TOML validity are not tested.
function inspectSeedSource(documents,trackedPaths,omitted){
 const result={scope:'explicit enabled Supabase seed path presence in exact Git inventory',
  status:'NOT_TESTED',configs:[],omitted,database_execution:'NOT_TESTED'};
 const tracked=new Set(trackedPaths);
 let findings=false,partial=omitted.length>0,checked=false;
 function withoutComment(line){
  let quote=null;
  for(let i=0;i<line.length;i++){
   const c=line[i];
   if(!quote){
    if(c==='#')return line.slice(0,i);
    if(c==='"'||c==="'"){
     if(line.slice(i,i+3)===c.repeat(3))throw Error('NON_LITERAL_TOML');
     quote=c;
    }
   }else if(c==='\\'&&quote==='"')i++;
   else if(c===quote)quote=null;
  }
  if(quote)throw Error('NON_LITERAL_TOML');
  return line;
 }
 for(const d of documents){
  const row={path:d.path,blob_sha:d.sha,status:'NOT_TESTED',coverage:'NOT_TESTED',found:[],missing:[],review:[]};
  result.configs.push(row);
  const uncertain=code=>{row.status='PARTIAL';row.coverage='PARTIAL';row.review.push({code});partial=true;};
  if(typeof d.text!=='string'||d.text.length>65536){uncertain('CONFIG_READ_UNAVAILABLE');continue;}
  const lines=d.text.split(/\r?\n/);
  if(lines.length>2048){uncertain('CONFIG_LINE_LIMIT');continue;}
  let headers=0,table='',unsupported=false;
  const values=new Map();
  try{
   for(let i=0;i<lines.length;i++){
    const line=withoutComment(lines[i]).trim();
    if(!line)continue;
    if(line.startsWith('[')){
     const h=line.match(/^\[([A-Za-z0-9_-]+(?:\.[A-Za-z0-9_-]+)*)\]$/);
     if(!h){unsupported=true;break;}
     table=h[1];
     if(table==='db.seed')headers++;
    }else if(table==='db.seed'){
     const m=line.match(/^(enabled|sql_paths)\s*=\s*(.*)$/);
     if(!m||values.has(m[1])){unsupported=true;break;}
     values.set(m[1],{raw:m[2],line:i+1});
    }
   }
  }catch{unsupported=true;}
  if(unsupported||headers!==1||!['true','false'].includes(values.get('enabled')?.raw)){
   uncertain('EXPLICIT_SEED_SECTION_UNSUPPORTED_OR_MISSING');continue;
  }
  if(values.get('enabled').raw==='false'){row.review.push({code:'SEED_EXPLICITLY_DISABLED'});continue;}
  const pattern=values.get('sql_paths');
  const pathToken='"[^"\\\\]*"|\'[^\']*\'';
  const array=new RegExp('^\\[\\s*(?:(?:'+pathToken+')(?:\\s*,\\s*(?:'+pathToken+'))*\\s*,?)?\\s*\\]$');
  if(!pattern||!array.test(pattern.raw)){
   uncertain('SEED_PATH_ARRAY_UNSUPPORTED_OR_MISSING');continue;
  }
  const requested=[...pattern.raw.matchAll(/"([^"\\]*)"|'([^']*)'/g)].map(x=>x[1]??x[2]);
  if(!requested.length){uncertain('NO_EXPLICIT_PATHS');continue;}
  const prefix=d.path.slice(0,-'config.toml'.length);
  const seen=new Set();
  for(const raw of requested){
   const path=raw.replace(/^\.\//,'');
   if(!/^[A-Za-z0-9_.-]+(?:\/[A-Za-z0-9_.-]+)*\.sql$/.test(path)||path.split('/').some(x=>x==='.'||x==='..')||seen.has(path)){
    row.review.push({code:'PATH_REQUIRES_REVIEW',line:pattern.line});partial=true;continue;
   }
   seen.add(path);
   checked=true;
   const item={path:prefix+path,line:pattern.line};
   if(tracked.has(item.path))row.found.push(item);
   else{row.missing.push(item);findings=true;}
  }
  row.coverage=row.review.length?'PARTIAL':'SCOPED_COMPLETE';
  row.status=row.missing.length?'STATIC_FINDINGS':row.coverage==='PARTIAL'?'PARTIAL':'STATIC_PASS';
 }
 result.status=findings?'STATIC_FINDINGS':partial?'PARTIAL':checked?'STATIC_PASS':'NOT_TESTED';
 return result;
}
module.exports={inspectSeedSource};
