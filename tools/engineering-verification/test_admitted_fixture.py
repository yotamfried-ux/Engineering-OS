"""Trusted operator admission for historical fixture evidence, never execution."""
import hashlib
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

if __name__=="__main__":unittest.main()
