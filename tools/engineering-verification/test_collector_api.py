"""Real HTTP collector boundary; separate read and intake credentials."""
import base64
import hashlib
import http.client
import json
from pathlib import Path
import subprocess
import selectors
import sys
import time
from threading import Thread
import unittest
from wsgiref.simple_server import make_server

from collector_api import Collector, collector_api
from research_api import Tenant, research_api
from test_research_api import QuietHandler
from test_admitted_fixture import AdmissionTest

def fingerprint(token):return hashlib.sha256(token.encode()).hexdigest()
def b64(raw):return base64.b64encode(raw).decode()

class CollectorTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        AdmissionTest.setUpClass()
        cls.addClassCleanup(AdmissionTest.doClassCleanups)
    def setUp(self):
        self.a=AdmissionTest()
        self.addCleanup(self.a.doCleanups)
        self.a.setUp()
        f=self.a.f
        self.f=f
        self.reader="r"*40
        self.writer="w"*40
        self.other="o"*40
        readers={fingerprint(self.reader):Tenant("research",f.s.mirrors,f.s.policy,f.s.keyring,frozenset())}
        self.collectors={fingerprint(self.writer):Collector("research",f.e.keyring,frozenset()),
                         fingerprint(self.other):Collector("other",f.e.keyring,frozenset())}
        app=collector_api(research_api(f.store,readers,evidence_ledger=f.ledger),
                          self.a.a,f.ledger,self.collectors,clock=lambda:self.a.now)
        self.server=make_server("127.0.0.1",0,app,handler_class=QuietHandler)
        self.addCleanup(self.server.server_close)
        worker=Thread(target=self.server.serve_forever,kwargs={"poll_interval":0.01})
        worker.start()
        self.addCleanup(worker.join,2)
        self.addCleanup(self.server.shutdown)
        self.payload=json.dumps(f.record,sort_keys=True,separators=(",",":")).encode()
        self.body={"request_id":"req","run_id":"run-1","check_id":".:browser","attempt_id":"attempt-1",
                   "receipt":b64(self.payload),"signature":b64(f.e.sign(self.payload)),"artifact":b64(f.native)}
    def call(self,token=None,body=None,method="POST",path="/v1/fixture-evidence",content_type="application/json"):
        raw=json.dumps(self.body if body is None else body).encode() if not isinstance(body,bytes) else body
        headers={"Content-Type":content_type}
        if token:headers["Authorization"]="Bearer "+token
        conn=http.client.HTTPConnection("127.0.0.1",self.server.server_port,timeout=4)
        try:
            conn.request(method,path,body=raw if method=="POST" else None,headers=headers)
            res=conn.getresponse()
            self.assertEqual(res.getheader("Cache-Control"),"no-store")
            return res.status,json.loads(res.read())
        finally:conn.close()
    def test_registered_evidence_and_read_report(self):
        self.a.register()
        status,data=self.call(self.writer)
        self.assertEqual(status,200)
        self.assertEqual(data["status"],"FIXTURE_PASS")
        self.assertIs(data["release_authorized"],False)
        status,report=self.call(self.reader,method="GET",path="/v1/plans/req/reports/run-1")
        self.assertEqual(status,200)
        self.assertEqual(report["counts"]["fixture_observations"],1)
        self.assertEqual(report["counts"]["target_not_tested"],3)
        self.assertEqual(report["decision"],"NO_GO")
        self.assertEqual(self.call(self.writer)[0],409)
    def test_role_and_tenant_isolation(self):
        self.a.register()
        self.assertEqual(self.call()[0],401)
        self.assertEqual(self.call(self.reader)[0],401)
        self.assertEqual(self.call(self.other)[0],404)
        self.assertEqual(self.call(self.writer,method="GET",path="/v1/plans/req/reports/run-1")[0],401)
        self.assertEqual(self.f.report()["counts"]["fixture_observations"],0)
    def test_unregistered_and_mutated_context(self):
        self.assertEqual(self.call(self.writer)[0],404)
        self.a.register()
        self.assertEqual(self.call(self.writer,body=self.body|{"expected":self.f.browser})[0],400)
        self.assertEqual(self.call(self.writer,body=self.body|{"artifact":b64(self.f.native+b" ")})[0],422)
        self.assertEqual(self.call(self.writer,body=self.body|{"signature":b64(b"x"*64)})[0],422)
        self.assertEqual(self.f.report()["counts"]["fixture_observations"],0)
        self.assertEqual(self.call(self.writer)[0],200)
    def test_request_bounds(self):
        self.a.register()
        for body in (b'{"receipt":"a","receipt":"b"}',self.body|{"receipt":"!!!"},
                     self.body|{"tenant":"research"},self.body|{"signature":"YQ=="}):
            with self.subTest(body=str(body)[:50]):
                self.assertEqual(self.call(self.writer,body=body)[0],400)
        conn=http.client.HTTPConnection("127.0.0.1",self.server.server_port,timeout=4)
        try:
            conn.request("POST","/v1/fixture-evidence",headers={"Authorization":"Bearer "+self.writer,
                "Content-Type":"application/json","Content-Length":"750001"})
            res=conn.getresponse()
            self.assertEqual(res.status,413)
            self.assertEqual(json.loads(res.read())["error"],"REQUEST_TOO_LARGE")
        finally:conn.close()
        self.assertEqual(self.call(self.writer,content_type="text/plain")[0],415)
        self.assertEqual(self.call(self.writer,method="GET")[0],405)
        self.assertEqual(self.call(self.writer,path="/v1/fixture-evidence?tenant=other")[0],400)
        self.assertEqual(self.f.report()["counts"]["fixture_observations"],0)
    def test_expired_admission(self):
        self.a.register()
        self.a.now+=60
        self.assertEqual(self.call(self.writer)[0],422)
        self.assertEqual(self.f.report()["counts"]["fixture_observations"],0)

    def test_launcher_protected_collector_configuration_and_real_intake(self):
        self.a.register()
        root=self.f.e.workspace
        plan_db=self.f.s.repo/"plans.sqlite3"
        for path in (plan_db,self.f.path,self.a.db):path.chmod(0o600)
        (root/"policy.json").write_bytes(self.f.s.policy)
        cfg=root/"reader.json"
        cfg.write_text(json.dumps({"schema_version":1,"tenants":{"research":{
            "token_sha256":[fingerprint(self.reader)],"policy":"policy.json",
            "issuer_keys":{"owner-1":self.f.s.keyring["owner-1"].hex()},
            "mirrors":[{"repository":self.f.s.approval["repository"],"issuer":"owner-1",
                        "git_dir":str(self.f.s.repo/".git")}],"revoked":[]}}}))
        ccfg=root/"collector.json"
        data={"schema_version":1,"collectors":{"research":{"token_sha256":[fingerprint(self.writer)],
              "issuer_keys":{k:v.hex() for k,v in self.f.e.keyring.items()},"revoked":[]}}}
        ccfg.write_text(json.dumps(data))
        command=[sys.executable,"-B",str(Path(__file__).with_name("research_server.py")),
                 "--config",str(cfg),"--database",str(plan_db),"--evidence-database",str(self.f.path),
                 "--collector-config",str(ccfg),"--admission-database",str(self.a.db),"--port","0"]
        def check():
            return subprocess.run(command+["--check"],capture_output=True,text=True,timeout=4)
        good=check()
        self.assertEqual(good.returncode,0,good.stderr)
        data["collectors"]["research"]["token_sha256"]=[fingerprint(self.reader)]
        ccfg.write_text(json.dumps(data))
        bad=check()
        self.assertEqual(bad.returncode,2)
        self.assertIn("DUPLICATE_CREDENTIAL",bad.stderr)
        data["collectors"]["research"]["token_sha256"]=[fingerprint(self.writer)]
        ccfg.write_text(json.dumps(data))
        proc=subprocess.Popen(command,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True)
        try:
            with selectors.DefaultSelector() as sel:
                sel.register(proc.stdout,selectors.EVENT_READ)
                self.assertTrue(sel.select(4),"launcher not ready")
            ready=json.loads(proc.stdout.readline())
            self.assertEqual(ready["host"],"127.0.0.1")
            def send(method,path,token,body=None):
                conn=http.client.HTTPConnection("127.0.0.1",ready["port"],timeout=4)
                try:
                    conn.request(method,path,body=body,headers={"Authorization":"Bearer "+token,"Content-Type":"application/json"})
                    res=conn.getresponse()
                    return res.status,json.loads(res.read())
                finally:conn.close()
            self.assertEqual(send("POST","/v1/fixture-evidence",self.writer,json.dumps(self.body))[0],200)
            status,report=send("GET","/v1/plans/req/reports/run-1",self.reader)
            self.assertEqual(status,200)
            self.assertEqual(report["counts"]["fixture_observations"],1)
            self.assertEqual(report["decision"],"NO_GO")
        finally:
            proc.terminate()
            try:proc.communicate(timeout=3)
            except subprocess.TimeoutExpired:
                proc.kill();proc.communicate(timeout=3)

if __name__=="__main__":unittest.main()
