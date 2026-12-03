"""Real HTTP collector boundary; separate read and intake credentials."""
import base64
import hashlib
import http.client
import json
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

if __name__=="__main__":unittest.main()
