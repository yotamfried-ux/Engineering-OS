"""Run fixed self-authored fixtures with Tori's pinned JS tools; never target code."""
import errno,hashlib,json,os,socket,subprocess,tempfile
from pathlib import Path
from runtime_contract import summarize
ROOT=Path("/opt/eos-tori-runtime")
NODE=ROOT/"node"
DEPS=ROOT/"node_modules"
def command(args,work):
    p=subprocess.run([str(NODE),*map(str,args)],cwd=work,timeout=45,capture_output=True,env={"PATH":str(ROOT)+":/usr/bin:/bin","HOME":str(work),"CI":"true","NO_COLOR":"1","FORCE_COLOR":"0","NEXT_TELEMETRY_DISABLED":"1","XDG_CACHE_HOME":str(work/"cache")})
    if len(p.stdout)+len(p.stderr)>262144:raise RuntimeError("OUTPUT_LIMIT")
    return p
def docker_socket_denied():
    # InaccessiblePaths may expose an inaccessible placeholder inode.
    # A connection that merely sees a stopped daemon is NOT isolation.
    for path in ("/run/docker.sock","/var/run/docker.sock"):
        with socket.socket(socket.AF_UNIX,socket.SOCK_STREAM) as client:
            client.settimeout(1)
            try:client.connect(path)
            except OSError as exc:
                if exc.errno not in (errno.ENOENT,errno.EACCES,errno.EPERM,errno.ENOTSOCK):return False
            else:return False
    return True
def qualify():
    status=dict(l.split(":",1) for l in Path("/proc/self/status").read_text().splitlines() if ":" in l)
    boundary={"nonroot":os.geteuid()!=0,"no_new_privileges":status["NoNewPrivs"].strip()=="1","no_caps":int(status["CapEff"].strip(),16)==0,"loopback_only":{n for _,n in socket.if_nameindex()}=={"lo"},"tool_readonly":not os.access(ROOT,os.W_OK) and not os.access(DEPS,os.W_OK),"docker_socket_denied":docker_socket_denied(),"host_token_absent":all(k not in os.environ for k in ("GITHUB_TOKEN","GH_TOKEN","SUPABASE_SECRET_KEY","VERCEL_TOKEN"))}
    if not all(boundary.values()):raise RuntimeError("BOUNDARY "+repr(boundary))
    rows=[];observations=[]
    for family in ("types","lint","unit"):
        for variant in ("clean","invalid" if family!="unit" else "mutant"):
            with tempfile.TemporaryDirectory(prefix="eos-tori-tool-") as tmp:
                work=Path(tmp);(work/"node_modules").symlink_to(DEPS,target_is_directory=True)
                if family=="types":
                    (work/"input.ts").write_text("const count: number = "+("2" if variant=="clean" else "'wrong'")+";\n")
                    p=command([DEPS/"typescript/bin/tsc","--noEmit","--strict","--skipLibCheck","--types","node","input.ts"],work)
                    out=p.stdout.decode(errors="replace")
                    diagnostic=not out.strip() if variant=="clean" else "TS2322" in out and "input.ts(1," in out
                    detail={"stdout_sha256":hashlib.sha256(p.stdout).hexdigest(),"expected_diagnostic":"none" if variant=="clean" else "TS2322"}
                elif family=="lint":
                    (work/"input.js").write_text("export const n = "+("2" if variant=="clean" else "unknownValue")+";\n")
                    p=command([DEPS/"eslint/bin/eslint.js","--no-config-lookup","--rule","no-undef:error","--format","json","input.js"],work)
                    report=json.loads(p.stdout)
                    messages=[m for r in report for m in r["messages"]]
                    diagnostic=messages==[] if variant=="clean" else len(messages)==1 and messages[0]["ruleId"]=="no-undef" and messages[0]["severity"]==2
                    detail={"rule_ids":[m["ruleId"] for m in messages],"report_sha256":hashlib.sha256(p.stdout).hexdigest()}
                else:
                    (work/"fee.test.mjs").write_text("import { test, expect } from 'vitest';\ntest('fee',()=>expect(3*"+("2" if variant=="clean" else "3")+").toBe(6));\n")
                    p=command([DEPS/"vitest/vitest.mjs","run","--root",work,"--reporter=json","--outputFile=report.json","--maxWorkers=1"],work)
                    raw=(work/"report.json").read_bytes();report=json.loads(raw)
                    diagnostic=report["numTotalTests"]==1 and report["numPendingTests"]==0 and report["numPassedTests"]==(1 if variant=="clean" else 0) and report["numFailedTests"]==(0 if variant=="clean" else 1) and report["success"]==(variant=="clean")
                    detail={"total":report["numTotalTests"],"passed":report["numPassedTests"],"failed":report["numFailedTests"],"report_sha256":hashlib.sha256(raw).hexdigest()}
                row={"case":family+"-"+variant,"exit":p.returncode,"diagnostic":bool(diagnostic)}
                rows.append(row);observations.append({"case":row["case"],**detail})
                if not diagnostic:raise RuntimeError("NATIVE_DIAGNOSTIC "+repr(row)+" "+p.stderr[-2000:].decode(errors="replace"))
    verdict=summarize(rows)
    if verdict!="FIXTURE_VERIFIED":raise RuntimeError("NATIVE_CONTROL "+repr(rows))
    versions={k:json.loads((DEPS/k/"package.json").read_text())["version"] for k in ("typescript","eslint","vitest")}
    if versions!={"typescript":"5.9.3","eslint":"10.12.0","vitest":"5.0.3"}:raise RuntimeError("VERSION_DRIFT")
    return {"status":verdict,"scope":"self-authored fixtures using Tori locked toolchain only","boundary":boundary,"versions":versions,"node_sha256":hashlib.sha256(NODE.read_bytes()).hexdigest(),"controls":rows,"observations":observations,"target_status":"NOT_TESTED","target_code_executed":False,"execution_authorized":False,"release_authorized":False}
if __name__=="__main__":print(json.dumps(qualify(),sort_keys=True))
