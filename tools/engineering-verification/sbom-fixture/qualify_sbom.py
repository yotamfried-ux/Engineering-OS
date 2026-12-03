"""Native Syft fixed lockfile inventory controls, no arbitrary target."""
import hashlib,json,os,socket,subprocess,tempfile
from pathlib import Path
ROOT=Path("/opt/eos-sbom")
SYFT=ROOT/"syft"
EXPECTED={"clean":{("lodash","4.17.21"),("minimist","1.2.8")},"changed":{("lodash","4.17.20"),("minimist","1.2.8")},"missing":{("lodash","4.17.21")}}
def inspect(mode):
    with tempfile.TemporaryDirectory(prefix="eos-sbom-") as tmp:
        path=Path(tmp)
        pkg={"name":"eos-sbom-fixture","version":"1.0.0","dependencies":dict(EXPECTED[mode])}
        lock={"name":pkg["name"],"version":pkg["version"],"lockfileVersion":3,"requires":True,"packages":{"":pkg}}
        for name,version in sorted(EXPECTED[mode]):
            lock["packages"]["node_modules/"+name]={"version":version,"resolved":f"https://registry.npmjs.org/{name}/-/{name}-{version}.tgz"}
        (path/"package.json").write_text(json.dumps(pkg))
        (path/"package-lock.json").write_text(json.dumps(lock))
        proc=subprocess.run([str(SYFT),"scan","dir:"+tmp,"-o","syft-json"],env={"PATH":"/usr/bin:/bin","HOME":"/tmp","SYFT_CHECK_FOR_APP_UPDATE":"false"},capture_output=True,timeout=25)
        if proc.returncode or not 0<len(proc.stdout)<=524288:raise ValueError("SYFT_EXECUTION_FAILED")
        raw=json.loads(proc.stdout)
        rows=[(a["name"],a["version"]) for a in raw["artifacts"] if a.get("type")=="npm"]
        actual=set(rows)-{("eos-sbom-fixture","1.0.0")}
        if actual!=EXPECTED[mode] or len(rows)!=len(set(rows)):raise ValueError("INVENTORY_MISMATCH "+repr(rows))
        return {"scenario":mode,"status":"PASS" if actual==EXPECTED["clean"] else "FAIL","inventory":sorted(actual),
                "delta":{"missing":sorted(EXPECTED["clean"]-actual),"unexpected":sorted(actual-EXPECTED["clean"])},
                "native_sbom":raw,"raw_sha256":hashlib.sha256(proc.stdout).hexdigest()}
if __name__=="__main__":
    status=dict(line.split(":",1) for line in Path("/proc/self/status").read_text().splitlines() if ":" in line)
    boundary={"nonroot":os.geteuid()!=0,"no_new_privileges":status["NoNewPrivs"].strip()=="1","no_effective_caps":int(status["CapEff"].strip(),16)==0,"loopback_only":{n for _,n in socket.if_nameindex()}=={"lo"},"tool_readonly":not os.access(ROOT,os.W_OK)}
    if not all(boundary.values()):raise SystemExit("BOUNDARY_FAILED")
    rows=[inspect(mode) for mode in EXPECTED]
    if [r["status"] for r in rows]!=["PASS","FAIL","FAIL"]:raise SystemExit("CONTROL_MISMATCH")
    print(json.dumps({"status":"FIXTURE_VERIFIED","scope":"npm lock manifest inventory fixture only","boundary":boundary,"tool_sha256":hashlib.sha256(SYFT.read_bytes()).hexdigest(),"tool_version":subprocess.check_output([str(SYFT),"version"],text=True).strip(),"results":rows,"target_status":"NOT_TESTED","release_authorized":False},sort_keys=True))
