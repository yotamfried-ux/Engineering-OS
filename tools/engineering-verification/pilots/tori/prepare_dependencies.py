"""Prepare a disposable dependency acquisition directory from verified Git blobs.
Only package.json and package-lock.json are copied; no target code or .npmrc.
No lifecycle script is executed by this program.
"""
import hashlib,json,os,sys
from pathlib import Path
from verify_source import observe,git
from dependency_policy import validate_lock
ROOT=Path(__file__).resolve().parent
def prepare(repo,destination):
    inventory=json.loads((ROOT/"source-inventory.json").read_text())
    proof=observe(repo,inventory)
    if proof["target"]["tree"]!="35a0f4b0bcb64f55f9618385c4787d18c68f2328":raise ValueError("TREE_MISMATCH")
    destination.mkdir(mode=0o700)
    files={}
    for name in ("package.json","package-lock.json"):
        raw=git(repo,"cat-file","blob",inventory["sources"][name])
        if hashlib.sha256(raw).hexdigest()!=proof["checked_blobs"][name]["sha256"]:raise ValueError("SOURCE_DRIFT")
        (destination/name).write_bytes(raw)
        files[name]=hashlib.sha256(raw).hexdigest()
    lock=json.loads((destination/"package-lock.json").read_bytes())
    counts=validate_lock(lock)
    if counts!={"registry_entries":731,"bundled_entries":6,"lifecycle_entries":4,"total_entries":737}:raise ValueError("DEPENDENCY_SCOPE_DRIFT "+repr(counts))
    return {"status":"ACQUISITION_POLICY_VERIFIED","target":proof["target"],"counts":counts,"files":files,"target_code_executed":False,"release_authorized":False,"execution_authorized":False}
if __name__=="__main__":
    print(json.dumps(prepare(Path(sys.argv[1]),Path(sys.argv[2])),sort_keys=True))
