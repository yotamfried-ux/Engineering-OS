"""Run Semgrep CE on self-authored fixtures, not target applications."""
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
from semgrep_adapter import normalize

RULES = """rules:
  - id: eos-fixture-eval
    languages: [python]
    severity: ERROR
    message: Dynamic evaluation fixture
    pattern: eval(...)
  - id: eos-fixture-shell
    languages: [python]
    severity: ERROR
    message: Shell invocation fixture
    pattern: subprocess.run(..., shell=True, ...)
  - id: eos-fixture-md5
    languages: [python]
    severity: WARNING
    message: Weak hash fixture
    pattern: hashlib.md5(...)
"""
def main():
    image=Path(sys.argv[1]).read_text().strip()
    if not re.fullmatch(r"(?:docker.io/)?semgrep/semgrep@sha256:[0-9a-f]{64}",image):
        raise SystemExit("unexpected image digest")
    out=Path(sys.argv[2])
    cases=[
      ("literal-data","import ast\nvalue = ast.literal_eval('123')\n",[]),
      ("dynamic-evaluation","def parse(data):\n    return eval(data)\n",["eos-fixture-eval"]),
      ("shell-disabled","import subprocess\nsubprocess.run(['echo','hello'], shell=False)\n",[]),
      ("shell-enabled","import subprocess\nsubprocess.run('echo hello', shell=True)\n",["eos-fixture-shell"]),
      ("sha256","import hashlib\nhashlib.sha256(b'fixture')\n",[]),
      ("weak-hash","import hashlib\nhashlib.md5(b'fixture')\n",["eos-fixture-md5"]),
    ]
    results=[]
    common=["docker","run","--rm","--network=none","--read-only","--cap-drop=ALL","--security-opt=no-new-privileges","--user","65534:65534","--memory=1g","--cpus=2","--pids-limit=128","--tmpfs","/tmp:rw,nosuid,nodev,size=128m","-e","HOME=/tmp","-e","SEMGREP_SEND_METRICS=off","-e","SEMGREP_ENABLE_VERSION_CHECK=0"]
    version=subprocess.check_output(common+[image,"semgrep","--version"],timeout=30,text=True).strip()
    if version!="1.187.0": raise SystemExit("unexpected version")
    with tempfile.TemporaryDirectory(prefix="eos-sast-") as td:
        base=Path(td);base.chmod(0o755)
        (base/"rules.yml").write_text(RULES)
        for name,source,expected in cases:
            (base/"fixture.py").write_text(source)
            try:
                cp=subprocess.run(common+["--mount",f"type=bind,src={base},dst=/src,readonly","-w","/src",image,
                  "semgrep","scan","--config","rules.yml","--json","--error","--strict","--metrics=off","--disable-version-check","--no-git-ignore","--jobs","1","fixture.py"],capture_output=True,timeout=45)
                result=normalize(cp.returncode,cp.stdout)
                result["exit_code"]=cp.returncode
                if result["status"]=="ERROR":
                    print("fixture diagnostic",name,cp.stderr.decode("utf-8",errors="replace")[-1500:])
                    print("fixture JSON diagnostic",cp.stdout.decode("utf-8",errors="replace")[:1000])
            except (OSError,subprocess.TimeoutExpired):
                result={"status":"ERROR","reason":"TOOL_EXECUTION","release_authorized":False}
            match=result.get("status")==("FAIL" if expected else "PASS") and result.get("rule_ids")==expected
            results.append({"case":name,"expected_rule_ids":expected,"matched":match,"result":result,
                            "input_sha256":hashlib.sha256(source.encode()).hexdigest()})
    payload={"scope":"six self-authored code fixtures; three local rules; not comprehensive SAST",
      "tool":"semgrep","version":version,"image":image,"rules_sha256":hashlib.sha256(RULES.encode()).hexdigest(),
      "revision":os.environ.get("GITHUB_SHA","local"),"run_id":os.environ.get("GITHUB_RUN_ID","local"),
      "cases":results,"passed":sum(r["matched"] for r in results),"total":len(results),"release_authorized":False}
    out.write_text(json.dumps(payload,indent=2,sort_keys=True)+"\n")
    print(json.dumps(payload,sort_keys=True))
    if not all(r["matched"] for r in results): raise SystemExit("fixture controls failed")
if __name__=="__main__": main()
