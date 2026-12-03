"""Candidate traceability only: exact scenario references in pinned test-source bytes."""
import hashlib,json,re,sys
from pathlib import Path
from verify_source import observe,git
class TraceabilityBlocked(ValueError):pass
ROOT=Path(__file__).resolve().parent
TOKEN=re.compile(r"(?<![A-Za-z0-9_-])[A-Z]+-[0-9]+(?![A-Za-z0-9_-])")
def test_path(path):
    return (path.startswith("supabase/tests/") and path.endswith(".sql")) or (path.startswith("tests/") and path.endswith((".ts",".tsx",".js",".mjs",".sql"))) or path.endswith((".test.ts",".test.tsx",".spec.ts",".spec.tsx",".test.js",".spec.js"))
def references(path,raw,scenario_ids):
    if not test_path(path):return []
    try:source=raw.decode("utf-8")
    except UnicodeError as exc:raise TraceabilityBlocked("INVALID_TEST_SOURCE") from exc
    out=[]
    for n,line in enumerate(source.splitlines(),1):
        for m in TOKEN.finditer(line):
            if m[0] in scenario_ids:out.append({"scenario":m[0],"path":path,"line":n,"state":"CANDIDATE_REFERENCE_ONLY"})
    return out
def scan(repo):
    inventory=json.loads((ROOT/"source-inventory.json").read_text())
    proof=observe(repo,inventory)
    ids={x["id"] for x in inventory["scenarios"] if x["scope"]=="REQUIRED"}
    critical={x["id"] for x in inventory["scenarios"] if x["priority"]=="P0"}
    rows=[];files=0;total_bytes=0;blobs={}
    for line in git(repo,"ls-tree","-r","-z",proof["target"]["commit"]).split(b"\0"):
        if not line:continue
        meta,path=line.split(b"\t",1);path=path.decode("utf-8")
        if not test_path(path):continue
        mode,kind,oid=meta.decode().split()
        if mode not in ("100644","100755") or kind!="blob":raise TraceabilityBlocked("NONREGULAR_TEST_SOURCE")
        raw=git(repo,"cat-file","blob",oid);total_bytes+=len(raw);files+=1
        if files>600 or total_bytes>16*1024*1024:raise TraceabilityBlocked("SCAN_BUDGET")
        if hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()!=oid:raise TraceabilityBlocked("BLOB_DRIFT")
        found=references(path,raw,ids)
        if found:blobs[path]=oid;rows.extend(found)
    covered={x["scenario"] for x in rows}
    return {"status":"CANDIDATE_TRACEABILITY_OBSERVED","target":proof["target"],"test_source_files":files,"test_source_bytes":total_bytes,"reference_count":len(rows),"required_scenarios":len(ids),"with_reference":len(covered),"critical_with_reference":len(critical&covered),"critical_without_reference":sorted(critical-covered),"without_reference":sorted(ids-covered),"referenced_blobs":blobs,"references":rows,"target_status":"NOT_TESTED","target_code_executed":False,"execution_authorized":False,"release_authorized":False}
if __name__=="__main__":
    report=scan(Path(sys.argv[1]))
    Path(sys.argv[2]).write_text(json.dumps(report,sort_keys=True)+"\n")
    print(json.dumps({k:v for k,v in report.items() if k not in ("references","referenced_blobs")},sort_keys=True))
