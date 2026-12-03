"""Native offline configuration and alert-rule fixtures, with no target input."""
from pathlib import Path
import hashlib,json,os,socket,subprocess,sys,tempfile
ROOT=Path("/opt/eos-ops-quality")
def execute(args,work):
    p=subprocess.run([str(ROOT/args[0]),*args[1:]],cwd=work,timeout=45,capture_output=True,
        env={"PATH":"/usr/bin:/bin","HOME":str(work),"XDG_CACHE_HOME":str(work/"cache"),"TRIVY_NO_PROGRESS":"true"})
    if len(p.stdout)+len(p.stderr)>524288:raise ValueError("OUTPUT_LIMIT")
    return p
def trivy():
    rows=[]
    for mode,user in (("nonroot","10001"),("root","root")):
        with tempfile.TemporaryDirectory(prefix="eos-trivy-") as directory:
            p=Path(directory); target=p/"fixture";target.mkdir()
            (target/"Dockerfile").write_text("FROM scratch\nUSER "+user+"\nENTRYPOINT [\"/app\"]\n")
            result=execute(["trivy","config","--skip-check-update","--skip-version-check","--misconfig-scanners","dockerfile","--include-non-failures","--format","json","--exit-code","0",str(target)],p)
            if result.returncode!=0:raise RuntimeError("TRIVY "+str(result.returncode)+" stdout="+result.stdout[-4000:].decode(errors="replace")+" stderr="+result.stderr[-4000:].decode(errors="replace"))
            raw=json.loads(result.stdout)
            matches=[x for a in raw.get("Results",[]) for x in a.get("Misconfigurations",[]) if x.get("AVDID")=="AVD-DS-0002" or x.get("ID")=="DS002"]
            if len(matches)!=1:raise ValueError("RULE_MISSING_OR_DUPLICATE "+repr([(x.get("ID"),x.get("AVDID"),x.get("Status")) for a in raw.get("Results",[]) for x in a.get("Misconfigurations",[])]))
            observed=matches[0]["Status"]
            expected="PASS" if mode=="nonroot" else "FAIL"
            if observed!=expected:raise ValueError("RULE_MISMATCH "+str(observed))
            rows.append({"scenario":mode,"rule":"AVD-DS-0002","expected":expected,"status":observed,
                        "native_exit":result.returncode,"raw_report":raw,"raw_sha256":hashlib.sha256(result.stdout).hexdigest()})
    return rows
ALERT="""groups:
- name: fixture
  rules:
  - alert: ServiceDown
    expr: up{job="fixture"} == 0
    for: 1m
    labels:
      severity: critical
"""
TEST="""rule_files:
- alerts.yml
evaluation_interval: 1m
tests:
- interval: 1m
  input_series:
  - series: 'up{job="fixture",instance="local"}'
    values: '1 1 1 1'
  alert_rule_test:
  - eval_time: 3m
    alertname: ServiceDown
    exp_alerts: []
- interval: 1m
  input_series:
  - series: 'up{job="fixture",instance="local"}'
    values: '0 0 0 0'
  alert_rule_test:
  - eval_time: 3m
    alertname: ServiceDown
    exp_alerts:
    - exp_labels:
        job: fixture
        instance: local
        severity: critical
"""
def prometheus():
    rows=[]
    for mode in ("clean","inverted_alert","invalid_rule"):
        with tempfile.TemporaryDirectory(prefix="eos-promtool-") as directory:
            p=Path(directory)
            rule=ALERT if mode=="clean" else ALERT.replace("== 0","== 1") if mode=="inverted_alert" else ALERT.replace('up{job="fixture"} == 0',"'('")
            (p/"alerts.yml").write_text(rule);(p/"test.yml").write_text(TEST)
            args=["promtool","check","rules","alerts.yml"] if mode=="invalid_rule" else ["promtool","test","rules","test.yml"]
            result=execute(args,p)
            expected=0 if mode=="clean" else 1
            if result.returncode!=expected:raise RuntimeError("PROMTOOL "+result.stdout.decode(errors="replace")+result.stderr.decode(errors="replace"))
            output=(result.stdout+result.stderr).decode(errors="replace")
            if mode=="inverted_alert" and "ServiceDown" not in output:raise ValueError("EXPECTED_ALERT_DIAGNOSTIC")
            if mode=="invalid_rule" and "parse" not in output.lower():raise ValueError("EXPECTED_PARSE_DIAGNOSTIC")
            rows.append({"scenario":mode,"status":"PASS" if expected==0 else "FAIL","native_exit":result.returncode,"native_output":output})
    return rows
if __name__=="__main__":
    proc=dict(line.split(":",1) for line in Path("/proc/self/status").read_text().splitlines() if ":" in line)
    boundary={"nonroot":os.geteuid()!=0,"no_new_privileges":proc["NoNewPrivs"].strip()=="1","no_effective_caps":int(proc["CapEff"].strip(),16)==0,"loopback_only":{n for _,n in socket.if_nameindex()}=={"lo"},"tool_readonly":not os.access(ROOT,os.W_OK)}
    if not all(boundary.values()):raise SystemExit("BOUNDARY")
    tool=sys.argv[1]
    if tool not in ("trivy","promtool"):raise SystemExit("UNSUPPORTED")
    rows=trivy() if tool=="trivy" else prometheus()
    print(json.dumps({"status":"FIXTURE_VERIFIED","scope":"fixed offline "+tool+" fixture only","tool":tool,
        "tool_sha256":hashlib.sha256((ROOT/tool).read_bytes()).hexdigest(),"boundary":boundary,
        "results":rows,"target_status":"NOT_TESTED","release_authorized":False},sort_keys=True))
