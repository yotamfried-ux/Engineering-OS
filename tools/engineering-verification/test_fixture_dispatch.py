"""Dispatch lifecycle controls. HTTP client cannot select arbitrary code or paths."""
import hashlib,json,http.client,tempfile,unittest
from pathlib import Path
from threading import Thread
from concurrent.futures import ThreadPoolExecutor
from wsgiref.simple_server import make_server
from test_research_api import QuietHandler
from fixture_dispatch import DispatchStore, WorkerUncertain, dispatch_api, run_one

def fingerprint(s):return hashlib.sha256(s.encode()).hexdigest()

class DispatchTest(unittest.TestCase):
    def setUp(self):
        directory=tempfile.TemporaryDirectory();self.addCleanup(directory.cleanup)
        self.path=Path(directory.name)/"jobs.sqlite3"
        self.store=DispatchStore(self.path)
        self.token="d"*40;self.other="e"*40
        self.now=2000
        self.credentials={fingerprint(self.token):"research",fingerprint(self.other):"other"}
        self.server=make_server("127.0.0.1",0,dispatch_api(self.store,self.credentials,clock=lambda:self.now),handler_class=QuietHandler)
        self.addCleanup(self.server.server_close)
        thread=Thread(target=self.server.serve_forever,kwargs={"poll_interval":0.01})
        thread.start();self.addCleanup(thread.join,2);self.addCleanup(self.server.shutdown)
    def call(self,method="POST",job="job-1",token="default",body=None):
        if token=="default":token=self.token
        headers={"Content-Type":"application/json"}
        if token:headers["Authorization"]="Bearer "+token
        wire=json.dumps({"fixture":"compile-controls-v1"} if body is None else body) if method=="POST" else None
        conn=http.client.HTTPConnection("127.0.0.1",self.server.server_port,timeout=3)
        try:
            conn.request(method,"/v1/fixture-jobs/"+job,body=wire,headers=headers)
            r=conn.getresponse();self.assertEqual(r.getheader("Cache-Control"),"no-store")
            return r.status,json.loads(r.read())
        finally:conn.close()
    def test_queue_idempotency_restart_and_claim(self):
        status,job=self.call()
        self.assertEqual(status,202)
        self.assertEqual(job["state"],"QUEUED")
        self.assertEqual(self.call(),(202,job))
        other=DispatchStore(self.path)
        claimed=other.claim(now=2001)
        self.assertEqual(claimed["job_id"],"job-1")
        self.assertEqual(claimed["tenant"],"research")
        self.assertIsNone(self.store.claim(now=2001))
        self.assertEqual(self.call("GET")[1]["state"],"RUNNING")
    def test_auth_scope_and_fixed_input(self):
        self.assertEqual(self.call(token=None)[0],401)
        for body in ({"fixture":"shell"},{"fixture":"compile-controls-v1","command":"anything"},{"fixture":"compile-controls-v1","tenant":"other"}):
            self.assertEqual(self.call(body=body)[0],400)
        self.assertEqual(self.call("GET")[0],404)
        self.call()
        self.assertEqual(self.call("GET",token=self.other)[0],404)
        self.assertEqual(self.call("DELETE")[0],405)
    def test_concurrent_claim_exactly_once(self):
        self.call()
        with ThreadPoolExecutor(max_workers=4) as pool:
            claims=list(pool.map(lambda _:DispatchStore(self.path).claim(now=2001),range(4)))
        self.assertEqual(sum(c is not None for c in claims),1)
    def test_failure_is_terminal_without_retry(self):
        self.call()
        def fail(job):raise RuntimeError("private diagnostic")
        self.assertTrue(run_one(self.store,runner=fail,clock=lambda:2001))
        status,job=self.call("GET")
        self.assertEqual(status,200);self.assertEqual(job["state"],"BLOCKED")
        self.assertNotIn("private diagnostic",json.dumps(job))
        self.assertFalse(run_one(self.store,runner=fail,clock=lambda:2002))
        self.assertEqual(self.call()[1],job)
    def test_cancel_and_expire_without_execution(self):
        self.call()
        self.assertEqual(self.call("POST",job="job-1/cancel",body={})[1]["state"],"CANCELLED")
        self.assertIsNone(self.store.claim(now=2001))
        self.call(job="job-2")
        self.assertIsNone(self.store.claim(now=2301))
        self.assertEqual(self.call("GET",job="job-2")[1]["state"],"BLOCKED")
    def test_invalid_runner_output_cannot_pass(self):
        self.call()
        self.assertTrue(run_one(self.store,runner=lambda job:{"release_authorized":True},clock=lambda:2001))
        self.assertEqual(self.call("GET")[1]["state"],"BLOCKED")

    def test_unverified_worker_pauses_claims_across_reopen(self):
        self.call()

        def uncertain(_job):
            raise WorkerUncertain("private runtime diagnostic")

        self.assertTrue(run_one(self.store, runner=uncertain, clock=lambda: 2001))
        status, job = self.call("GET")
        self.assertEqual(status, 200)
        self.assertEqual(job["state"], "BLOCKED")
        self.assertEqual(job["result"], {"reason": "WORKER_OUTCOME_UNVERIFIED",
                                         "cleanup_verified": False, "operator_review_required": True})
        self.assertEqual(self.call(), (200, job))
        self.assertEqual(self.call("POST", job="job-2", token=self.other)[0], 202)
        reopened = DispatchStore(self.path)
        self.assertIsNone(reopened.claim(now=2002))
        self.assertEqual(reopened.get("other", "job-2")["state"], "QUEUED")
        self.assertEqual(reopened.get("research", "job-1"), job)

if __name__=="__main__":unittest.main()
