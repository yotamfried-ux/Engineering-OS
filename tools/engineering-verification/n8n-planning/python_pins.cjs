'use strict';

// Narrow source check. Does not resolve dependencies, follow requirement includes,
// evaluate environment markers, contact package registries or run target code.
function inspectPythonPins(documents, omitted) {
 const result={scope:'literal Python requirements declarations only',status:'NOT_TESTED',
  files:[],omitted,dependency_resolution:'NOT_TESTED',vulnerability_scan:'NOT_TESTED',target_code_executed:false};
 let partial=omitted.length>0, found=false;
 for(const d of documents){
  const row={path:d.path,blob_sha:d.sha,counts:{pinned:0,unpinned:0,review:0},observations:[]};
  result.files.push(row);
  if(typeof d.text!=='string'){partial=true;row.reason='TEXT_UNAVAILABLE';continue;}
  const lines=d.text.split(/\r?\n/);
  if(lines.length>512){partial=true;row.reason='LINE_LIMIT';continue;}
  let continued=false;
  for(let i=0;i<lines.length;i++){
   const value=lines[i].replace(/(?:^|\s)#.*$/,'').trim();
   if(!value)continue;
   const pending=continued;
   continued=value.endsWith('\\');
   const m=!pending&&!continued&&value.length<=512&&value.match(/^([A-Za-z0-9](?:[A-Za-z0-9_.-]*[A-Za-z0-9])?)(?:\[[A-Za-z0-9_.\s,-]+\])?\s*(.*)$/);
   const version=/^(?:[0-9]+!)?[0-9]+(?:\.[0-9]+)*(?:(?:a|b|rc|\.post|\.dev)[0-9]+)*(?:\+[A-Za-z0-9]+(?:\.[A-Za-z0-9]+)*)?$/i;
   const spec=m&&m[2].trim(), exact=spec&&spec.match(/^==\s*(\S+)$/);
   if(m&&exact&&version.test(exact[1])){row.counts.pinned++;continue;}
   const qualifiers=spec?spec.split(',').map(x=>x.trim()):[];
   const range=qualifiers.length>0&&qualifiers.every(x=>{
    const a=x.match(/^(~=|==|!=|<=|>=|<|>)\s*(\S+)$/);
    return a&&(version.test(a[2])||(['==','!='].includes(a[1])&&/^[0-9]+(?:\.[0-9]+)*\.\*$/.test(a[2])));
   });
   if(m&&(spec===''||range)){
    found=true;row.counts.unpinned++;
    row.observations.push({line:i+1,code:'NOT_ONE_LITERAL_EXACT_PIN'});
   }else{
    partial=true;row.counts.review++;
    row.observations.push({line:i+1,code:'UNSUPPORTED_DECLARATION'});
   }
  }
  if(!Object.values(row.counts).some(Boolean)){partial=true;row.reason='NO_DECLARATIONS';}
 }
 if(documents.length||partial)result.status=partial?'PARTIAL':found?'STATIC_FINDINGS':'STATIC_PASS';
 return result;
}
module.exports={inspectPythonPins};
