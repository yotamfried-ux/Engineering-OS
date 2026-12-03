"""Real HTTP -> durable queue -> separate native Docker worker -> signed receipts."""
import base64,hashlib,http.client,json,os,selectors,subprocess,sys,tempfile,time
from pathlib import Path
from fixture_dispatch import DispatchStore,dispatch_run_id,run_one
from fixture_worker import collect_worker
from evidence_attestation import EvidenceLedger,verify_syntax_evidence,EvidenceBlocked

ROOT=Path(__file__).resolve().parent
def require(ok,code):
    if not ok:raise RuntimeError(code)
def main():
    with tempfile.TemporaryDirectory(prefix="eos-dispatch-") as directory:
        root=Path(directory);database=root/"jobs.sqlite3";config=root/"dispatcher.json"
        token=os.urandom(32).hex()
        config.write_text(json.dumps({"schema_version":1,"dispatchers":{hashlib.sha256(token.encode()).hexdigest():"research"}}))
        config.chmod(0o600)
        command=[sys.executable,"-B",str(ROOT/"dispatch_service.py")]
        server=subprocess.Popen(command+["serve","--config",str(config),"--database",str(database)],stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True)
        try:
            with selectors.DefaultSelector() as sel:
                sel.register(server.stdout,selectors.EVENT_READ)
                require(bool(sel.select(8)),"HTTP_NOT_READY")
            ready=json.loads(server.stdout.readline())
            require(ready["host"]=="127.0.0.1","HTTP_NOT_LOOPBACK")
            def request(method,job="native-job",auth=token,body=None):
                headers={"Content-Type":"application/json"}
                if auth:headers["Authorization"]="Bearer "+auth
                conn=http.client.HTTPConnection("127.0.0.1",ready["port"],timeout=5)
                try:
                    conn.request(method,"/v1/fixture-jobs/"+job,body=json.dumps(body) if body is not None else None,headers=headers)
                    res=conn.getresponse();require(res.getheader("Cache-Control")=="no-store","CACHE_CONTROL")
                    return res.status,json.loads(res.read())
                finally:conn.close()
            require(request("GET",auth=None)[0]==401,"AUTH")
            require(request("POST",body={"fixture":"compile-controls-v1","command":"other"})[0]==400,"ARBITRARY_INPUT")
            status,queued=request("POST",body={"fixture":"compile-controls-v1"})
            require(status==202 and queued["state"]=="QUEUED","QUEUE")
            require(request("POST",body={"fixture":"compile-controls-v1"})==(202,queued),"IDEMPOTENCY")
            worker=subprocess.run(command+["work-once","--database",str(database)],capture_output=True,text=True,timeout=150)
            require(worker.returncode==0,"WORKER_EXIT "+worker.stderr[-500:])
            status,job=request("GET")
            require(status==200 and job["state"]=="FIXTURE_VERIFIED","JOB_RESULT "+str(job["state"]))
            require(DispatchStore(database).get("research","native-job")==job,"DURABLE_RESULT")
            require(request("POST",body={"fixture":"compile-controls-v1"})==(200,job),"TERMINAL_IDEMPOTENCY")
            retry=subprocess.run(command+["work-once","--database",str(database)],capture_output=True,text=True,timeout=5)
            require(retry.returncode==0 and json.loads(retry.stdout)["status"]=="NO_JOB","NO_DUPLICATE_WORK")
            result=job["result"];run_id=dispatch_run_id(job)
            require(result["run_id"]==run_id,"RUN_BINDING")
            ledger=EvidenceLedger(root/"external-recheck.sqlite3")
            keys={"fixture-observer":bytes.fromhex(result["fixture_observer_public_key"])}
            for case in result["cases"]:
                proof={k:base64.b64decode(v,validate=True) for k,v in case["proof"].items()}
                binding=case["binding"]
                require(binding["run_id"]==run_id and binding["tenant"]=="research","RECEIPT_BINDING")
                # Independent replay ledger, but the fixture key is self-generated, not production issuer custody.
                verdict=verify_syntax_evidence(proof["receipt"],proof["signature"],proof["artifact"],binding,keys,frozenset(),ledger,now=int(time.time()))
                require(verdict["status"]==case["status"],"RECEIPT_VERDICT")
                try:verify_syntax_evidence(proof["receipt"],proof["signature"],proof["artifact"],binding,keys,frozenset(),ledger,now=int(time.time()))
                except EvidenceBlocked as exc:require(str(exc)=="EVIDENCE_REPLAY","REPLAY_REASON")
                else:raise RuntimeError("REPLAY_ACCEPTED")
            require(job["release_authorized"] is False and job["target_status"]=="NOT_TESTED","SCOPE")
            def stalled_fixture(_job):
                return collect_worker([sys.executable,"-c","import time; time.sleep(25)"],timeout=0.4)
            body={"fixture":"compile-controls-v1"}
            require(request("POST",job="deadline-job",body=body)[0]==202,"DEADLINE_QUEUE")
            store=DispatchStore(database)
            require(run_one(store,runner=stalled_fixture,clock=time.time),"DEADLINE_CONTROL_MISSING")
            deadline_status,stalled=request("GET",job="deadline-job")
            require(deadline_status==200 and stalled["state"]=="BLOCKED","DEADLINE_NOT_BLOCKED")
            require(stalled["result"]=={"reason":"WORKER_OUTCOME_UNVERIFIED","cleanup_verified":False,
                                        "operator_review_required":True},"DEADLINE_RESULT")
            require(request("POST",job="deadline-job",body=body)==(200,stalled),"DEADLINE_REPLAY")
            require(request("POST",job="pending-job",body=body)[0]==202,"POST_DEADLINE_QUEUE")
            reopened=DispatchStore(database)
            require(reopened.claim(now=int(time.time())) is None,"UNSAFE_CLAIM_AFTER_DEADLINE")
            require(request("GET",job="pending-job")[1]["state"]=="QUEUED","PENDING_JOB_CHANGED")
            print(json.dumps({"status":"FIXTURE_VERIFIED","http_queue":202,"http_terminal":200,
                              "receipt_rechecks":2,"replays_blocked":2,"separate_worker":True,
                              "durable_reopen":True,"duplicate_worker_blocked":True,
                              "deadline_control":{"http_status":deadline_status,"state":stalled["state"],
                                                  "duplicate_kept_blocked":True,"next_claim_paused":True,
                                                  **stalled["result"]},
                              "job":job,"release_authorized":False},sort_keys=True),flush=True)
        finally:
            server.terminate()
            try:server.communicate(timeout=5)
            except subprocess.TimeoutExpired:server.kill();server.communicate(timeout=5)
if __name__=="__main__":main()
