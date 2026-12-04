// Offline preparation only. Does not write the source tree or launch a process.
import { createHash } from "node:crypto";
import { readFileSync } from "node:fs";
import { pathToFileURL } from "node:url";
const EXPECTED = "db8b084a071fd5c9842bba308a294a7791e33a67a259c7c5db40514e7ee2d81e";
const PATCHES = {
  "": {
    "project_id": "\"eos-tori-local-research\""
  },
  "db.seed": {
    "enabled": "false",
    "sql_paths": "[]"
  },
  "studio": {
    "enabled": "false",
    "openai_api_key": "\"\""
  },
  "storage.s3_protocol": {
    "enabled": "false"
  },
  "storage.vector": {
    "enabled": "false"
  },
  "edge_runtime": {
    "enabled": "false"
  },
  "analytics": {
    "enabled": "false"
  },
  "auth.sms.twilio": {
    "auth_token": "\"\""
  },
  "auth.external.apple": {
    "secret": "\"\""
  },
  "experimental": {
    "s3_host": "\"\"",
    "s3_region": "\"\"",
    "s3_access_key": "\"\"",
    "s3_secret_key": "\"\""
  }
};
function deriveConfig(raw, digest) {
  if (typeof raw !== "string" || digest(raw) !== EXPECTED) throw Error("PINNED_CONFIG_MISMATCH");
  let section="", hits=new Set();
  const result=raw.split("\n").map(line=>{
    const heading=line.match(/^\[([a-zA-Z0-9_.]+)\]\s*$/);
    if(heading){section=heading[1];return line;}
    const key=line.match(/^([a-zA-Z0-9_]+)\s*=/);
    if(!key||!Object.hasOwn(PATCHES,section)||!Object.hasOwn(PATCHES[section],key[1])) return line;
    const identity=section+"."+key[1];
    if(hits.has(identity))throw Error("DUPLICATE_CONFIG_KEY");
    hits.add(identity);
    return key[1]+" = "+PATCHES[section][key[1]];
  }).join("\n");
  if(hits.size!==Object.values(PATCHES).reduce((n,v)=>n+Object.keys(v).length,0))throw Error("MISSING_CONFIG_KEY");
  if(/env\(/.test(result.split("\n").filter(l=>!l.trimStart().startsWith("#")).join("\n")))throw Error("EXTERNAL_ENV_REFERENCE");
  return "# EOS preparation only; not runner admission or network isolation.\n"+result;
}
const digest = value => createHash("sha256").update(value, "utf8").digest("hex");
export const prepareConfig = raw => deriveConfig(raw, digest);
if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) {
  if (process.argv.length !== 3) throw Error("usage: node prepare-local-config.mjs PINNED_CONFIG_TOML");
  process.stdout.write(prepareConfig(readFileSync(process.argv[2], "utf8")));
}
