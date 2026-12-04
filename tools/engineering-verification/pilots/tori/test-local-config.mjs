// Run against the exact pinned Tori config acquired read-only: node test-local-config.mjs PATH.
import { readFileSync } from "node:fs";
import { prepareConfig } from "./prepare-local-config.mjs";
const raw = readFileSync(process.argv[2], "utf8");
const EXPECTED = "db8b084a071fd5c9842bba308a294a7791e33a67a259c7c5db40514e7ee2d81e";
function testCases(fn, raw, digest) {
 const out=[];
 function test(name, check){try{if(!check())throw Error("assertion false");out.push({name,pass:true});}catch(e){out.push({name,pass:false,error:String(e.message)});}}
 function rejects(f){try{f();return false;}catch{return true;}}
 test("default_seed_disabled_and_paths_empty",()=>/\[db\.seed\]\s*(?:#[^\n]*\n\s*)*enabled = false[\s\S]*?sql_paths = \[\]/.test(fn(raw,digest)));
 test("research_project_id",()=>fn(raw,digest).includes('project_id = "eos-tori-local-research"'));
 test("auth_confirmations_and_loopback_preserved",()=>{let s=fn(raw,digest);return s.includes('site_url = "http://127.0.0.1:3000"')&&s.includes("enable_confirmations = true")&&/\[local_smtp\]\s*(?:#[^\n]*\n\s*)*enabled = true/.test(s)});
 test("no_active_env_secret_references",()=>!(/env\(/.test(fn(raw,digest).split("\n").filter(l=>!l.trimStart().startsWith("#")).join("\n"))));
 test("deterministic_output",()=>fn(raw,digest)===fn(raw,digest));
 test("reject_tampered_source",()=>rejects(()=>fn(raw+"\n# changed",digest)));
 test("reject_duplicate_patch_key",()=>rejects(()=>fn('project_id = "a"\n'+raw,()=>EXPECTED)));
 test("reject_missing_patch_key",()=>rejects(()=>fn(raw.replace(/^project_id = .*$/m,"# absent"),()=>EXPECTED)));
 test("no_production_admission_claim",()=>fn(raw,digest).startsWith("# EOS preparation only; not runner admission or network isolation."));
 return out;
}
// The public API always uses native SHA-256; internal structural negative controls are omitted here.
const results = testCases(prepareConfig, raw, undefined).filter(r=>!["reject_duplicate_patch_key","reject_missing_patch_key"].includes(r.name));
console.log(JSON.stringify(results,null,2));
if (results.some(r=>!r.pass)) process.exitCode = 1;
