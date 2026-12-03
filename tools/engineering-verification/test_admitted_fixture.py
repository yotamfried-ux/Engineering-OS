"""Trusted operator admission for historical fixture evidence, never execution."""
import hashlib
import http.client
import os
from pathlib import Path
from threading import Thread
from wsgiref.simple_server import make_server
from research_api import Tenant, research_api
from test_research_api import QuietHandler
import json
import sqlite3
import unittest

from admitted_fixture import FixtureAdmissions, AdmissionBlocked
from evidence_attestation import EvidenceBlocked
from test_mixed_report import MixedReportTest, sha

class AdmissionTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        MixedReportTest.setUpClass()
        cls.addClassCleanup(MixedReportTest.doClassCleanups)
    def setUp(self):
        self.f=MixedReportTest()
        self.addCleanup(self.f.doCleanups)
        self.f.setUp()
        self.now=self.f.record["finished_at"]
        self.db=self.f.e.workspace/"admissions.sqlite3"
        self.a=FixtureAdmissions(self.db,self.f.store)
    def register(self,**overrides):
        data={"tenant":"research","request_id":"req","binding":self.f.browser,
              "artifact_sha256":sha(self.f.native),"expires_at":self.now+60,"now":self.now}
        return self.a.register(**(data|overrides))
    def accept(self,artifact=None,record=None,**overrides):
        raw=self.f.native if artifact is None else artifact
        receipt=self.f.record if record is None else record
        payload=json.dumps(receipt,sort_keys=True,separators=(",",":")).encode()
        args={"tenant":"research","request_id":"req","run_id":"run-1","check_id":".:browser",
              "attempt_id":"attempt-1","payload":payload,"signature":self.f.e.sign(payload),
              "artifact":raw,"public_keys":self.f.e.keyring,"revoked":frozenset(),
              "ledger":self.f.ledger,"now":self.now}
        return self.a.accept(**(args|overrides))
    def test_unregistered_receipt_cannot_select_its_own_context(self):
        with self.assertRaisesRegex(AdmissionBlocked,"ADMISSION_NOT_FOUND"):
            self.accept()
        self.assertEqual(self.f.report()["counts"]["fixture_observations"],0)
        self.register()
        self.assertEqual(self.accept()["status"],"FIXTURE_PASS")
    def test_immutable_registration_and_restart(self):
        first=self.register()
        self.a=FixtureAdmissions(self.db,self.f.store)
        self.assertEqual(first,self.register())
        with self.assertRaisesRegex(AdmissionBlocked,"ADMISSION_CONFLICT"):
            self.register(artifact_sha256="f"*64)
        with self.assertRaisesRegex(AdmissionBlocked,"ADMISSION_CONFLICT"):
            self.register(expires_at=self.now+90)
        self.assertEqual(self.accept()["status"],"FIXTURE_PASS")
        with self.assertRaisesRegex(EvidenceBlocked,"EVIDENCE_REPLAY"):
            self.accept()
    def test_cross_context_and_signed_forgery_blocked(self):
        self.register()
        for field,value in (("tenant","other"),("request_id","other"),("run_id","other"),
                            ("check_id",".:syntax"),("attempt_id","other")):
            with self.subTest(field=field),self.assertRaisesRegex(AdmissionBlocked,"ADMISSION_NOT_FOUND"):
                self.accept(**{field:value})
        record={**self.f.record,"binding":{**self.f.browser,"job_id":"other"}}
        with self.assertRaisesRegex(EvidenceBlocked,"EVIDENCE_BINDING_MISMATCH"):
            self.accept(record=record)
        changed=self.f.native+b" "
        record={**self.f.record,"artifact_sha256":sha(changed)}
        with self.assertRaisesRegex(AdmissionBlocked,"ADMITTED_ARTIFACT_MISMATCH"):
            self.accept(artifact=changed,record=record)
        self.assertEqual(self.accept()["status"],"FIXTURE_PASS")
    def test_expiry_and_invalid_registration(self):
        with self.assertRaisesRegex(AdmissionBlocked,"INVALID_ADMISSION_WINDOW"):
            self.register(expires_at=self.now)
        with self.assertRaisesRegex(AdmissionBlocked,"INVALID_ADMISSION_WINDOW"):
            self.register(expires_at=self.now+301)
        self.register()
        with self.assertRaisesRegex(AdmissionBlocked,"ADMISSION_EXPIRED"):
            self.accept(now=self.now+60)
        with self.assertRaisesRegex(AdmissionBlocked,"ADMISSION_EXPIRED"):
            self.accept(now=self.now-1)
        self.assertEqual(self.f.report()["counts"]["fixture_observations"],0)
    def test_invalid_binding_and_corruption(self):
        with self.assertRaisesRegex(AdmissionBlocked,"INVALID_ADMISSION_BINDING"):
            self.register(binding={**self.f.browser,"adapter_sha256":"f"*64})
        self.register()
        with sqlite3.connect(self.db) as db:
            db.execute("UPDATE fixture_admissions SET payload=?", (b'{}',))
        with self.assertRaisesRegex(AdmissionBlocked,"STORED_ADMISSION_INVALID"):
            self.accept()
        self.assertEqual(self.f.report()["counts"]["fixture_observations"],0)


    def test_two_admitted_adapters_in_one_authenticated_report(self):
        self.register()
        self.assertEqual(self.accept()["status"],"FIXTURE_PASS")
        e=self.f.e
        self.a.register(tenant="research",request_id="req",binding=e.expected,
                        artifact_sha256=sha(e.artifact),now=self.now,expires_at=self.now+60)
        raw=e.payload()
        self.assertEqual(self.a.accept(tenant="research",request_id="req",run_id="run-1",
            check_id=".:syntax",attempt_id="attempt-1",payload=raw,signature=e.sign(raw),
            artifact=e.artifact,public_keys=e.keyring,revoked=frozenset(),
            ledger=self.f.ledger,now=self.now)["status"],"FIXTURE_PASS")
        self.a=FixtureAdmissions(self.db,self.f.store)
        from evidence_attestation import EvidenceLedger
        reopened=EvidenceLedger(self.f.path)
        tenants={hashlib.sha256(token.encode()).hexdigest():Tenant(
            tenant,self.f.s.mirrors,self.f.s.policy,self.f.s.keyring,frozenset())
            for tenant,token in (("research","a"*32),("other","b"*32))}
        app=research_api(self.f.store,tenants,evidence_ledger=reopened)
        server=make_server("127.0.0.1",0,app,handler_class=QuietHandler)
        self.addCleanup(server.server_close)
        thread=Thread(target=server.serve_forever,kwargs={"poll_interval":0.01})
        thread.start()
        self.addCleanup(thread.join,2)
        self.addCleanup(server.shutdown)
        def get(token):
            conn=http.client.HTTPConnection("127.0.0.1",server.server_port,timeout=3)
            try:
                conn.request("GET","/v1/plans/req/reports/run-1",
                             headers={"Authorization":"Bearer "+token} if token else {})
                response=conn.getresponse()
                self.assertEqual(response.getheader("Cache-Control"),"no-store")
                return response.status,json.loads(response.read())
            finally:conn.close()
        self.assertEqual(get(None)[0],401)
        self.assertEqual(get("b"*32)[0],404)
        status,report=get("a"*32)
        self.assertEqual(status,200)
        self.assertEqual(report,self.f.report(reopened))
        self.assertEqual(report["counts"]["fixture_pass"],2)
        self.assertEqual(report["counts"]["target_not_tested"],3)
        self.assertEqual(report["decision"],"NO_GO")
        self.assertIs(report["release_authorized"],False)
        proof=os.environ.get("EOS_MIXED_REPORT_PROOF")
        if proof:
            Path(proof).write_text(json.dumps(report,sort_keys=True,indent=2)+"\n",encoding="utf-8")

if __name__=="__main__":unittest.main()
