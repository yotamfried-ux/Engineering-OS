"""Read-only exact SQL inventory; lexical markers guide review, never authorize SQL."""
import hashlib,json,re,sys
from pathlib import Path
from verify_source import observe,git
ROOT=Path(__file__).resolve().parent
class InventoryBlocked(ValueError):pass
MIGRATION=re.compile(r"supabase/migrations/[0-9]{14}_[A-Za-z0-9_-]+\.sql")
TEST=re.compile(r"supabase/tests/(?:[A-Za-z0-9_-]+/)*[A-Za-z0-9_.-]+\.sql")
MARKERS={
 "row_security":r"\brow\s+level\s+security\b",
 "policy":r"\b(?:create|alter|drop)\s+policy\b",
 "security_definer":r"\bsecurity\s+definer\b",
 "external_or_extension":r"\b(?:net\s*\.|http_(?:get|post)\s*\(|dblink\s*\(|create\s+extension\b|cron\s*\.)",
 "pgtap_plan":r"\b(?:plan|no_plan)\s*\(",
 "privilege":r"\b(?:grant|revoke|create\s+role|alter\s+role)\b",
 "destructive":r"\b(?:drop\s+(?:table|schema|database)|truncate\s+|delete\s+from)\b",
 "dynamic_sql":r"\bexecute\s+",
 "psql_meta":r"(?m)^\s*\\"
}
def describe_sql(path,raw):
    if type(path) is not str or any(p in (".","..","") for p in path.split("/")) or type(raw) is not bytes or not 0<len(raw)<=2*1024*1024:
        raise InventoryBlocked("INVALID_SOURCE")
    if MIGRATION.fullmatch(path):kind="migration"
    elif TEST.fullmatch(path):kind="pgtap_candidate"
    elif path=="supabase/seed.sql":kind="seed"
    else:raise InventoryBlocked("INVALID_SQL_PATH")
    try:sql=raw.decode("utf-8")
    except UnicodeError as exc:raise InventoryBlocked("INVALID_UTF8") from exc
    if "\x00" in sql:raise InventoryBlocked("INVALID_SQL_TEXT")
    return {"path":path,"kind":kind,"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest(),
            "markers":sorted(k for k,v in MARKERS.items() if re.search(v,sql,re.I)),
            "review_status":"REVIEW_REQUIRED","execution_authorized":False}
def inventory(repo):
    source=json.loads((ROOT/"source-inventory.json").read_text())
    proof=observe(repo,source)
    if proof["target"]["tree"]!="35a0f4b0bcb64f55f9618385c4787d18c68f2328":raise InventoryBlocked("TREE_DRIFT")
    rows=[];total=0
    for entry in git(repo,"ls-tree","-r","-z",proof["target"]["commit"]).split(b"\0"):
        if not entry:continue
        meta,path=entry.split(b"\t",1);path=path.decode("utf-8")
        if not (path.startswith(("supabase/migrations/","supabase/tests/")) and path.endswith(".sql") or path=="supabase/seed.sql"):continue
        mode,kind,oid=meta.decode().split()
        if mode not in ("100644","100755") or kind!="blob":raise InventoryBlocked("NONREGULAR_SQL")
        raw=git(repo,"cat-file","blob",oid)
        total+=len(raw)
        if total>16*1024*1024 or len(rows)>=512:raise InventoryBlocked("BUDGET")
        if hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()!=oid:raise InventoryBlocked("BLOB_DRIFT")
        rows.append({**describe_sql(path,raw),"blob":oid})
    counts={k:sum(r["kind"]==k for r in rows) for k in ("migration","pgtap_candidate","seed")}
    if not counts["migration"] or not counts["pgtap_candidate"]:raise InventoryBlocked("INCOMPLETE_DATABASE_INPUT "+repr(counts))
    migration_ids=[r["path"].split("/")[-1][:14] for r in rows if r["kind"]=="migration"]
    if len(set(migration_ids))!=len(migration_ids):raise InventoryBlocked("DUPLICATE_MIGRATION_VERSION")
    return {"status":"DATABASE_SOURCE_INVENTORY_VERIFIED","target":proof["target"],"counts":counts,"seed_review":"PRESENT_REVIEW_REQUIRED" if counts["seed"] else "MISSING_DECLARED_SEED_REVIEW_REQUIRED","total_bytes":total,
            "marker_counts":{k:sum(k in r["markers"] for r in rows) for k in sorted(MARKERS)},
            "files":rows,"target_status":"NOT_TESTED","target_code_executed":False,"execution_authorized":False,"release_authorized":False}
if __name__=="__main__":
    result=inventory(Path(sys.argv[1]))
    Path(sys.argv[2]).write_text(json.dumps(result,sort_keys=True)+"\n")
    print(json.dumps({k:v for k,v in result.items() if k!="files"},sort_keys=True))
