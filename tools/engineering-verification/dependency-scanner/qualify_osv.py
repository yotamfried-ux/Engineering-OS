"""Actual scanner controls against ONE public advisory; no package installation."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import zipfile
from osv_adapter import normalize

ID = "GHSA-35jh-r3h4-6jhm"
def main():
    binary, advisory_path, out = (Path(x).resolve() for x in sys.argv[1:])
    advisory = advisory_path.read_bytes()
    obj = json.loads(advisory)
    if hashlib.sha1(b"blob "+str(len(advisory)).encode()+b"\x00"+advisory).hexdigest() != "530767e9991182e8796b4683ccd27d60e90c65be":
        raise SystemExit("advisory snapshot changed; review and re-pin before qualification")
    if len(advisory)>1048576 or obj.get("id")!=ID or not any(
        a.get("package",{}).get("name")=="lodash" and a.get("package",{}).get("ecosystem")=="npm"
        for a in obj.get("affected",[])):
        raise SystemExit("unexpected advisory")
    cases=[]
    with tempfile.TemporaryDirectory(prefix="eos-osv-") as td:
        base=Path(td)
        db=base/"cache"/"osv-scalibr"/"npm"
        db.mkdir(parents=True)
        with zipfile.ZipFile(db/"all.zip","w",compression=zipfile.ZIP_DEFLATED) as z:
            z.writestr(ID+".json",advisory)
        env={"PATH":"/usr/bin:/bin","HOME":td,"TMPDIR":td,"LANG":"C",
             "OSV_SCANNER_LOCAL_DB_CACHE_DIRECTORY":str(base/"cache")}
        for version,expected in [("4.17.20","FAIL"),("4.17.21","PASS")]:
            folder=base/version
            folder.mkdir()
            lock={"name":"fixture","version":"1.0.0","lockfileVersion":3,"requires":True,
                  "packages":{"":{"name":"fixture","version":"1.0.0","dependencies":{"lodash":version}},
                              "node_modules/lodash":{"version":version}}}
            path=folder/"package-lock.json"
            data=json.dumps(lock).encode()
            path.write_bytes(data)
            try:
                cp=subprocess.run([str(binary),"scan","source","--offline","--all-packages","--format","json","-L",str(path)],
                    cwd=folder,env=env,capture_output=True,timeout=30,check=False)
                result=normalize(cp.returncode,cp.stdout,{"name":"lodash","version":version,"ecosystem":"npm"})
                result["exit_code"]=cp.returncode
                if cp.returncode not in (0,1):
                    print("fixture scanner diagnostic:", cp.stderr.decode("utf-8",errors="replace")[:2000])
            except (OSError,subprocess.TimeoutExpired):
                result={"status":"ERROR","reason":"TOOL_EXECUTION","release_authorized":False}
            matched=result.get("status")==expected and (expected!="FAIL" or ID in result.get("advisory_ids",[]))
            cases.append({"package":"lodash","version":version,"expected":expected,"matched":matched,
                          "input_sha256":hashlib.sha256(data).hexdigest(),"result":result})
    payload={"scope":"one derived historical advisory fixture only; NOT complete vulnerability coverage","advisory":ID,
             "advisory_sha256":hashlib.sha256(advisory).hexdigest(),"advisory_modified":obj.get("modified"),
             "tool":"osv-scanner","version":"2.7.1","binary_sha256":hashlib.sha256(binary.read_bytes()).hexdigest(),
             "revision":os.environ.get("GITHUB_SHA","local"),"run_id":os.environ.get("GITHUB_RUN_ID","local"),
             "cases":cases,"passed":sum(c["matched"] for c in cases),"total":len(cases),"release_authorized":False}
    out.write_text(json.dumps(payload,indent=2,sort_keys=True)+"\n")
    print(json.dumps(payload,sort_keys=True))
    if not all(c["matched"] for c in cases):
        raise SystemExit("OSV fixture controls failed")
if __name__=="__main__":
    main()
