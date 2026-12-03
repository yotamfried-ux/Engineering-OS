"""Actual Next.js build on fixed self-authored controls using Tori lock toolchain."""
import hashlib,json,os,socket,subprocess,tempfile
from pathlib import Path
from build_contract import evaluate
from qualify_runtime import ROOT,NODE,DEPS,docker_socket_denied
def run():
    status=dict(l.split(":",1) for l in Path("/proc/self/status").read_text().splitlines() if ":" in l)
    boundary={"nonroot":os.geteuid()!=0,"no_new_privileges":status["NoNewPrivs"].strip()=="1","no_caps":int(status["CapEff"].strip(),16)==0,"loopback_only":{n for _,n in socket.if_nameindex()}=={"lo"},"tool_readonly":not os.access(ROOT,os.W_OK) and not os.access(DEPS,os.W_OK),"docker_socket_denied":docker_socket_denied(),"host_token_absent":all(k not in os.environ for k in ("GITHUB_TOKEN","GH_TOKEN","SUPABASE_SECRET_KEY","VERCEL_TOKEN"))}
    if not all(boundary.values()):raise RuntimeError("BOUNDARY "+repr(boundary))
    rows=[];observations=[]
    for mode in ("clean","invalid"):
        with tempfile.TemporaryDirectory(prefix="eos-next-build-") as tmp:
            work=Path(tmp);(work/"node_modules").symlink_to(DEPS,target_is_directory=True)
            (work/"pages").mkdir()
            (work/"package.json").write_text(json.dumps({"name":"fixed-next-fixture","version":"1.0.0","private":True}))
            (work/"next.config.cjs").write_text("module.exports={experimental:{cpus:1},outputFileTracingRoot:__dirname};\n")
            source="export default function Home(){return <main>EOS fixed build control</main>}\n" if mode=="clean" else "import missing from './eos-missing-module';\nexport default function Home(){return <main>{missing}</main>}\n"
            (work/"pages/index.js").write_text(source)
            env={"PATH":str(ROOT)+":/usr/bin:/bin","HOME":str(work),"CI":"true","NO_COLOR":"1","FORCE_COLOR":"0","NEXT_TELEMETRY_DISABLED":"1","XDG_CACHE_HOME":str(work/"cache")}
            p=subprocess.run([str(NODE),str(DEPS/"next/dist/bin/next"),"build","--webpack"],cwd=work,env=env,capture_output=True,timeout=110)
            if len(p.stdout)+len(p.stderr)>262144:raise RuntimeError("OUTPUT_LIMIT")
            build=work/".next/BUILD_ID";html=work/".next/server/pages/index.html"
            artifact=build.is_file() and html.is_file() and b"EOS fixed build control" in html.read_bytes()
            output=(p.stdout+p.stderr).decode(errors="replace")
            diagnostic="Module not found" in output and "eos-missing-module" in output
            row={"case":"build-"+mode,"exit":p.returncode,"artifact":artifact,"diagnostic":diagnostic}
            rows.append(row)
            observations.append({"case":row["case"],"source_sha256":hashlib.sha256(source.encode()).hexdigest(),"stdout_sha256":hashlib.sha256(p.stdout).hexdigest(),"stderr_sha256":hashlib.sha256(p.stderr).hexdigest(),"html_sha256":hashlib.sha256(html.read_bytes()).hexdigest() if artifact else None})
            if mode=="clean" and not (p.returncode==0 and artifact) or mode=="invalid" and not (p.returncode==1 and diagnostic and not artifact):
                raise RuntimeError("BUILD_CONTROL "+repr(row)+" "+output[-4000:])
    if evaluate(rows)!="FIXTURE_VERIFIED":raise RuntimeError("BUILD_CONTRACT")
    version=json.loads((DEPS/"next/package.json").read_text())["version"]
    if version!="16.4.2":raise RuntimeError("VERSION_DRIFT")
    return {"status":"FIXTURE_VERIFIED","scope":"self-authored fixed Next.js build controls using Tori locked toolchain only","boundary":boundary,"version":version,"node_sha256":hashlib.sha256(NODE.read_bytes()).hexdigest(),"controls":rows,"observations":observations,"target_status":"NOT_TESTED","target_code_executed":False,"execution_authorized":False,"release_authorized":False}
if __name__=="__main__":print(json.dumps(run(),sort_keys=True))
