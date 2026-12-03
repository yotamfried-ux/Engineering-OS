"""Bounded native Python quality fixtures; no arbitrary project input."""
from pathlib import Path
import hashlib,json,os,socket,subprocess,sys,tempfile,xml.etree.ElementTree as ET
ROOT=Path("/opt/eos-python-quality")
APP="def fee(n):\n    if n < 0:\n        raise ValueError('negative')\n    return n * 2\n"
TEST="""import pytest
from app import fee
def test_positive():
    assert fee(3)==6
def test_negative():
    with pytest.raises(ValueError):
        fee(-1)
"""
def run(args,cwd,expected):
    p=subprocess.run([sys.executable,"-B",*args],cwd=cwd,timeout=20,capture_output=True,
        env={"PATH":"/usr/bin:/bin","HOME":"/tmp","PYTHONPATH":str(ROOT/"deps"),"PYTHONDONTWRITEBYTECODE":"1",
             "PYTEST_DISABLE_PLUGIN_AUTOLOAD":"1"})
    if p.returncode!=expected or len(p.stdout)+len(p.stderr)>131072:
        raise RuntimeError("unexpected tool exit "+repr(args)+" "+str(p.returncode)+" "+p.stdout[-2000:].decode(errors="replace")+p.stderr[-2000:].decode(errors="replace"))
    return p
def unit(mode):
    with tempfile.TemporaryDirectory(prefix="eos-quality-") as tmp:
        path=Path(tmp)
        (path/"app.py").write_text(APP.replace("n * 2","n * 3") if mode=="mutant" else APP)
        (path/"test_app.py").write_text(TEST.split("def test_negative")[0] if mode=="missing_branch" else TEST)
        native=run(["-m","coverage","run","--branch","--source=app","-m","pytest","-q","-p","no:cacheprovider","--junitxml=tests.xml","test_app.py"],path,1 if mode=="mutant" else 0)
        run(["-m","coverage","json","-o","coverage.json"],path,0)
        report=json.loads((path/"coverage.json").read_text())
        xml=ET.parse(path/"tests.xml").getroot()
        suite=xml if xml.tag=="testsuite" else xml.find("testsuite")
        counts={k:int(suite.attrib[k]) for k in ("tests","failures","errors","skipped")}
        totals=report["totals"]
        expected_tests=1 if mode=="missing_branch" else 2
        expected_failures=1 if mode=="mutant" else 0
        if counts!={"tests":expected_tests,"failures":expected_failures,"errors":0,"skipped":0}:raise ValueError("TEST_COUNTS")
        if totals["num_branches"]!=2 or totals["covered_branches"]!=(1 if mode=="missing_branch" else 2):raise ValueError("BRANCH_COUNTS")
        return {"scenario":mode,"status":"PASS" if native.returncode==0 and totals["missing_branches"]==0 else "FAIL",
                "exit_code":native.returncode,"tests":counts,"coverage":totals,
                "raw_coverage":report,"junit_sha256":hashlib.sha256((path/"tests.xml").read_bytes()).hexdigest()}
def static(mode):
    with tempfile.TemporaryDirectory(prefix="eos-static-") as tmp:
        path=Path(tmp)
        (path/"app.py").write_text({"clean":APP,"syntax":"def broken(:\n pass\n","undefined":"def f():\n    return unknown_name\n"}[mode])
        if mode=="syntax":
            p=run(["-m","py_compile","app.py"],path,1)
            return {"scenario":mode,"status":"FAIL","compile_exit":p.returncode,"lint":"NOT_TESTED"}
        p=run(["-m","py_compile","app.py"],path,0)
        lint=run(["-m","ruff","check","--no-cache","--isolated","--select","F821","--output-format","json","app.py"],path,1 if mode=="undefined" else 0)
        rows=json.loads(lint.stdout)
        if [x["code"] for x in rows]!=(["F821"] if mode=="undefined" else []):raise ValueError("LINT_CODES")
        return {"scenario":mode,"status":"PASS" if lint.returncode==0 else "FAIL","compile_exit":p.returncode,"lint_exit":lint.returncode,"codes":[x["code"] for x in rows]}
if __name__=="__main__":
    proc=dict(line.split(":",1) for line in Path("/proc/self/status").read_text().splitlines() if ":" in line)
    boundary={"nonroot":os.geteuid()!=0,"no_new_privileges":proc["NoNewPrivs"].strip()=="1","no_effective_caps":int(proc["CapEff"].strip(),16)==0,"loopback_only":{n for _,n in socket.if_nameindex()}=={"lo"},"tool_readonly":not os.access(ROOT,os.W_OK)}
    if not all(boundary.values()):raise SystemExit("BOUNDARY")
    a=[static(m) for m in ("clean","syntax","undefined")]
    u=[unit(m) for m in ("clean","missing_branch","mutant")]
    if [x["status"] for x in a+u]!=["PASS","FAIL","FAIL","PASS","FAIL","FAIL"]:raise SystemExit("CONTROL_MISMATCH")
    import importlib.metadata as md
    print(json.dumps({"status":"FIXTURE_VERIFIED","scope":"self-authored Python quality fixture only","boundary":boundary,"versions":{k:md.version(k) for k in ("pytest","coverage","ruff")},"static":a,"unit_coverage_mutation":u,"target_status":"NOT_TESTED","release_authorized":False},sort_keys=True))
