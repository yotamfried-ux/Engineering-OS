"""Bounded native k6 experiment; no user target or arbitrary parameters."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import hashlib,json,math,os,socket,subprocess,threading,time

ROOT=Path("/opt/eos-performance")
K6=ROOT/"k6"
SCRIPT=ROOT/"workload.js"
THRESHOLDS={"http_req_failed":"rate<0.01","http_req_duration":"p(95)<200","checks":"rate==1"}

def verdict(raw, exit_code, observed):
    metrics=raw["metrics"]
    vals={k:metrics[k]["values"] for k in ("http_req_failed","http_req_duration","checks","http_reqs","iterations")}
    if vals["http_reqs"]["count"]!=20 or vals["iterations"]["count"]!=20 or observed!=20:
        raise ValueError("INCOMPLETE_WORKLOAD")
    error,latency,checks=vals["http_req_failed"]["rate"],vals["http_req_duration"]["p(95)"],vals["checks"]["rate"]
    if not all(type(x) in (int,float) and math.isfinite(x) for x in (error,latency,checks)) or not (0<=error<=1 and 0<=checks<=1 and latency>=0):
        raise ValueError("INVALID_METRIC")
    expected={"http_req_failed":error<.01,"http_req_duration":latency<200,"checks":checks==1}
    for name,threshold in THRESHOLDS.items():
        if metrics[name]["thresholds"]!={threshold:{"ok":expected[name]}}:
            raise ValueError("CONTRADICTORY_THRESHOLD")
    if exit_code != (0 if all(expected.values()) else 99):
        raise ValueError("CONTRADICTORY_EXIT")
    return {"status":"PASS" if all(expected.values()) else "FAIL","requests":observed,
            "error_rate":error,"p95_ms":latency,"p99_ms":vals["http_req_duration"]["p(99)"],
            "check_rate":checks,"thresholds":expected,"exit_code":exit_code}

def experiment(mode):
    lock=threading.Lock()
    count=0
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            nonlocal count
            if self.path!="/fixture":self.send_error(404);return
            with lock:count+=1
            if mode=="slow":time.sleep(.35)
            self.send_response(503 if mode=="errors" else 200)
            self.send_header("Content-Length","0")
            self.end_headers()
        def log_message(self,*args):pass
    server=ThreadingHTTPServer(("127.0.0.1",18765),Handler)
    thread=threading.Thread(target=server.serve_forever,daemon=True)
    thread.start()
    try:
        run=subprocess.run([str(K6),"run","--quiet","--no-color",str(SCRIPT)],capture_output=True,
                           timeout=25,env={"PATH":"/usr/bin:/bin","HOME":"/tmp","K6_NO_USAGE_REPORT":"true"})
    finally:
        server.shutdown();server.server_close();thread.join(3)
    if thread.is_alive() or len(run.stdout)>262144:raise ValueError("OUTPUT_OR_CLEANUP")
    raw=json.loads(run.stdout)
    result=verdict(raw,run.returncode,count)
    expected={"clean":"PASS","slow":"FAIL","errors":"FAIL"}[mode]
    if result["status"]!=expected or (mode=="slow" and result["thresholds"]["http_req_duration"]) or (mode=="errors" and result["thresholds"]["http_req_failed"]):
        raise ValueError("CONTROL_MISMATCH")
    return {"scenario":mode,"expected":expected,"result":result,"raw_summary":raw,"server_stopped":True}

if __name__=="__main__":
    proc=dict(line.split(":",1) for line in Path("/proc/self/status").read_text().splitlines() if ":" in line)
    boundary={"nonroot":os.geteuid()!=0,"no_new_privileges":proc["NoNewPrivs"].strip()=="1",
              "no_effective_caps":int(proc["CapEff"].strip(),16)==0,
              "loopback_only":{n for _,n in socket.if_nameindex()}=={"lo"},
              "fixture_readonly":not os.access(ROOT,os.W_OK)}
    if not all(boundary.values()):raise SystemExit("BOUNDARY_FAILED")
    results=[experiment(m) for m in ("clean","slow","errors")]
    print(json.dumps({"status":"FIXTURE_VERIFIED","scope":"bounded local k6 fixture only","boundary":boundary,
          "tool_sha256":hashlib.sha256(K6.read_bytes()).hexdigest(),"tool_version":subprocess.check_output([str(K6),"version"],text=True).strip(),
          "results":results,"target_status":"NOT_TESTED","release_authorized":False},sort_keys=True))
