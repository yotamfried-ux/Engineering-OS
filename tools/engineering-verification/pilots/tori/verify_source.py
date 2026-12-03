"""Read-only acquisition proof: Git objects only, never checkout or run Tori code."""
import hashlib,json,os,re,subprocess,sys
from pathlib import Path
from pilot_plan import compile_plan
ROOT=Path(__file__).resolve().parent
MAX_BLOB=2*1024*1024
def git(repo,*args):
    env={"PATH":"/usr/bin:/bin","HOME":str(repo.parent),"GIT_CONFIG_NOSYSTEM":"1","GIT_CONFIG_GLOBAL":"/dev/null","GIT_TERMINAL_PROMPT":"0","GIT_OPTIONAL_LOCKS":"0","GIT_NO_REPLACE_OBJECTS":"1"}
    p=subprocess.run(["/usr/bin/git","-c","core.hooksPath=/dev/null","-C",str(repo),*args],env=env,capture_output=True,timeout=25)
    if p.returncode!=0 or len(p.stdout)>MAX_BLOB:raise ValueError("GIT_READ_FAILED")
    return p.stdout
def observe(repo,inventory):
    plan=compile_plan(inventory)
    commit=git(repo,"rev-parse","FETCH_HEAD^{commit}").decode().strip()
    if commit!=inventory["commit"]:raise ValueError("COMMIT_MISMATCH")
    tree=git(repo,"rev-parse",commit+"^{tree}").decode().strip()
    if not re.fullmatch("[a-f0-9]{40}",tree):raise ValueError("TREE_ID")
    entries=git(repo,"ls-tree","-r","-z",commit).split(b"\0")
    modes={};paths=set()
    for row in entries:
        if not row:continue
        meta,path=row.split(b"\t",1)
        mode,kind,oid=meta.decode().split()
        if path in paths or mode not in ("100644","100755","120000","160000"):raise ValueError("TREE_ENTRY")
        paths.add(path);modes[mode]=modes.get(mode,0)+1
    if not paths:raise ValueError("EMPTY_TREE")
    checked={}
    for path,expected in inventory["sources"].items():
        oid=git(repo,"rev-parse",commit+":"+path).decode().strip()
        if oid!=expected:raise ValueError("BLOB_MISMATCH")
        raw=git(repo,"cat-file","blob",oid)
        blob=hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()
        if blob!=oid:raise ValueError("BLOB_BYTES_MISMATCH")
        checked[path]={"blob":oid,"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}
        if path=="package-lock.json":
            lock=json.loads(raw)
            if lock["lockfileVersion"]!=inventory["stack"]["lockfile_version"] or len(lock["packages"])!=inventory["stack"]["lock_entries"]:raise ValueError("LOCK_DRIFT")
    return {"status":"SOURCE_OBJECTS_VERIFIED","target":{"repository":inventory["repository"],"commit":commit,"tree":tree},"inventory_sha256":plan["inventory_sha256"],"tracked_objects":len(paths),"modes":modes,"checked_blobs":checked,"checkout_performed":False,"target_code_executed":False,"protected_deployed_mirror":False,"execution_authorized":False,"release_authorized":False,"decision":"NO_GO"}
if __name__=="__main__":
    print(json.dumps(observe(Path(sys.argv[1]),json.loads((ROOT/"source-inventory.json").read_text())),sort_keys=True))
