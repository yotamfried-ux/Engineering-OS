import fs from 'node:fs';
import {createHash} from 'node:crypto';
function eda(csv,or) {
  function parse(s){let row=[],f="",q=false,out=[];for(let i=0;i<s.length;i++){let c=s[i];if(q){if(c==='"'){if(s[i+1]==='"'){f+='"';i++}else q=false}else f+=c}else if(c==='"')q=true;else if(c===','){row.push(f);f=""}else if(c==='\n'){row.push(f.replace(/\r$/,""));out.push(row);row=[];f=""}else f+=c}if(row.length||f){row.push(f);out.push(row)}if(q)throw Error("unterminated quote");return out}
  const round=x=>Number.isFinite(x)?+x.toFixed(6):null;
  const mean=a=>a.reduce((s,x)=>s+x,0)/a.length;
  const sd=a=>Math.sqrt(mean(a.map(x=>(x-mean(a))**2)));
  const quant=(a,p)=>{if(!a.length)return NaN;let x=[...a].sort((a,b)=>a-b),i=(x.length-1)*p,k=Math.floor(i);return x[k]+(x[Math.ceil(i)]-x[k])*(i-k)};
  const stats=a=>{if(!a.length)return {n:0};let q1=quant(a,.25),q3=quant(a,.75);return {n:a.length,mean:round(mean(a)),sd:round(sd(a)),min:round(Math.min(...a)),p05:round(quant(a,.05)),q1:round(q1),median:round(quant(a,.5)),q3:round(q3),p95:round(quant(a,.95)),max:round(Math.max(...a)),iqr_outliers:a.filter(x=>x<q1-1.5*(q3-q1)||x>q3+1.5*(q3-q1)).length}};
  const corr=(a,b)=>{if(a.length<3||!sd(a)||!sd(b))return null;const x=mean(a),y=mean(b);return round(mean(a.map((v,i)=>(v-x)*(b[i]-y)))/(sd(a)*sd(b)))};
  const rank=a=>{let r=Array(a.length),s=a.map((v,i)=>({v,i})).sort((a,b)=>a.v-b.v);for(let i=0;i<s.length;){let j=i+1;while(j<s.length&&s[j].v===s[i].v)j++;for(let k=i;k<j;k++)r[s[k].i]=(i+j-1)/2+1;i=j}return r};
  const rows=parse(csv),h=rows.shift(),cols=["aesthetics_rating","learnability","efficency","usability_rating","design_quality_rating"];
  if(h.slice(0,7).join(",")!=="rico_id,task,"+cols.join(","))throw Error("schema mismatch");
  const by=new Map(),missing=Object.fromEntries(cols.map(x=>[x,0])),invalid={...missing},rawDup=new Set();let bad=0,dup=0,badShape=0,badId=0;
  for(const r of rows){let fail=false;if(r.length!==h.length){badShape++;bad++;continue}if(!/^\d+$/.test(r[0])){badId++;fail=true}const v=cols.map((c,i)=>{let s=r[i+2];if(!s.trim()){missing[c]++;fail=true;return NaN}let n=+s;if(!Number.isFinite(n)||n<1||n>(i===1||i===2?5:10)){invalid[c]++;fail=true}return n});if(fail){bad++;continue}const key=JSON.stringify(r);if(rawDup.has(key))dup++;rawDup.add(key);if(!by.has(r[0]))by.set(r[0],[]);by.get(r[0]).push(v)}
  const screens=[...by.values()].map(a=>({n:a.length,y:cols.map((_,i)=>mean(a.map(v=>v[i]))),s:cols.map((_,i)=>sd(a.map(v=>v[i]))),range:cols.map((_,i)=>Math.max(...a.map(v=>v[i]))-Math.min(...a.map(v=>v[i])))}));
  const count=a=>Object.fromEntries([...new Set(a)].sort((a,b)=>a-b).map(x=>[x,a.filter(v=>v===x).length]));
  const labels=Object.fromEntries(cols.map((c,i)=>{const a=screens.map(x=>x.y[i]),max=i===1||i===2?5:10;return [c,{annotation:stats([...by.values()].flatMap(x=>x.map(v=>v[i]))),screen_mean:stats(a),mean_within_screen_sd:round(mean(screens.filter(x=>x.n>1).map(x=>x.s[i]))),screens_with_rater_range_ge2:screens.filter(x=>x.range[i]>=2).length,histogram:Object.fromEntries(Array.from({length:max},(_,j)=>[j+1,a.filter(v=>Math.floor(v)===j+1).length]))}]}));
  const matrices={pearson:{},spearman:{}};for(let i=0;i<cols.length;i++){matrices.pearson[cols[i]]={};matrices.spearman[cols[i]]={};for(let j=0;j<cols.length;j++){const a=screens.map(x=>x.y[i]),b=screens.map(x=>x.y[j]);matrices.pearson[cols[i]][cols[j]]=corr(a,b);matrices.spearman[cols[i]][cols[j]]=corr(rank(a),rank(b))}}
  const bins=a=>({weak:a.filter(v=>v<4.5).length,medium:a.filter(v=>v>=4.5&&v<7.5).length,strong:a.filter(v=>v>=7.5).length});
  const features=["type_scale_ratio","media_full_share","bordered_top8_share","heavy_text_share","repeat_share","colourfulness"];
  const rec=or.records;let groups={};for(const group of [...new Set(rec.map(r=>r.group))]){const a=rec.filter(r=>r.group===group);groups[group]={n:a.length,features:Object.fromEntries(features.map(f=>[f,{missing:a.filter(r=>!Number.isFinite(r[f])).length,...stats(a.map(r=>r[f]).filter(Number.isFinite))}]))}}
  const strata={};for(const group of Object.keys(groups))for(const w of [...new Set(rec.filter(r=>r.group===group).map(r=>r.width))]){const a=rec.filter(r=>r.group===group&&r.width===w);strata[group+"@"+w]={n:a.length,features:Object.fromEntries(features.map(f=>[f,stats(a.map(r=>r[f]).filter(Number.isFinite))]))}}
  return {schema_version:1,scope:"descriptive EDA, not model training or qualification; UICrit full corpus already inspected, not a fresh holdout; OR no human labels, heterogeneous screens, benchmark captures potentially degraded",uicrit:{rows:rows.length,valid:rows.length-bad,rejected:bad,bad_shape:badShape,bad_id:badId,missing,invalid,exact_duplicate_rows:dup,unique_screens:screens.length,raters_per_screen:count(screens.map(x=>x.n)),labels,correlation:matrices,frozen_pilot_class_counts:bins(screens.map(x=>x.y[0]))},or:{n:rec.length,duplicate_case_group:rec.length-new Set(rec.map(r=>r.group+":"+r.case_code)).size,groups,strata,quality_label_count:0,missing_policy:"not imputed; descriptive groups only, no valid pooled reference comparison"}}
}
const [a,b]=process.argv.slice(2);if(!b)throw Error('usage: node eda-v0.1.mjs uicrit_public.csv or-baseline-v1.json');
const read=(p,sha)=>{const d=fs.readFileSync(p);const h=createHash('sha1').update('blob '+d.length+'\0').update(d).digest('hex');if(h!==sha)throw Error('input changed: '+p);return d.toString('utf8')};
console.log(JSON.stringify(eda(read(a,'a7abf4ff0cb9f3879c01d89b90d2473caba44117'),JSON.parse(read(b,'010b17988920fd87be0d4bfe7c7d3041553553aa'))),null,2));
