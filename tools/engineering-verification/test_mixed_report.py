"""Multi-adapter signed plan and historical native evidence integration."""
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
import sqlite3
import unittest

from evidence_attestation import EvidenceBlocked, EvidenceLedger
from plan_store import PlanStore
from research_report import ReportBlocked, accept_fixture, build_report
import test_scope_approval as scope
import test_evidence_attestation as evidence

ROOT=Path(__file__).parent
NATIVE=ROOT/"evidence"/"v1.0-accessibility-db-native-report.json"
ADAPTER=ROOT/"browser-accessibility"/"qualify_accessibility.py"
def sha(raw): return hashlib.sha256(raw).hexdigest()

class MixedReportTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        scope.ScopeApprovalTest.setUpClass()
        cls.addClassCleanup(scope.ScopeApprovalTest.doClassCleanups)
    def setUp(self):
        self.s=scope.ScopeApprovalTest()
        self.addCleanup(self.s.doCleanups)
        self.s.setUp()
        self.e=evidence.EvidenceAttestationTest()
        self.addCleanup(self.e.doCleanups)
        self.e.setUp()
        self.native=NATIVE.read_bytes()
        self.native_report=json.loads(self.native)
        self.s.policy=json.dumps({"version":"1","profile":"research","checks":{
            "review":{"mode":"manual","critical":True,"required_evidence":["review"]},
            "syntax":{"mode":"native","critical":True,"adapter":"python-syntax",
                      "adapter_sha256":self.e.expected["adapter_sha256"],"required_evidence":["syntax"]},
            "browser":{"mode":"native","critical":True,"adapter":"browser-axe-db",
                       "adapter_sha256":sha(ADAPTER.read_bytes()),"required_evidence":["browser"]}},
            "tiers":{"default":{"baseline":["review"],"capabilities":{"node":["syntax","browser"]}}}},
            sort_keys=True).encode()
        self.s.approval["policy_sha256"]=sha(self.s.policy)
        self.store=PlanStore(self.s.repo/"plans.sqlite3")
        raw=self.s.payload()
        self.plan=self.store.submit("research","req",self.s.mirrors,self.s.policy,raw,
                  self.s.sign(raw),self.s.keyring,frozenset(),now=2000)
        self.path=self.e.workspace/"mixed.sqlite3"
        self.ledger=EvidenceLedger(self.path)
        self.e.expected.update(plan_sha256=self.plan.sha256,policy_sha256=self.s.approval["policy_sha256"],
            repository=self.s.approval["repository"],commit_sha=self.s.approval["commit"],tree_sha=self.s.approval["tree"],
            check_id=".:syntax")
        self.e.record["binding"]=self.e.expected.copy()
        self.browser={**self.e.expected,"adapter_id":"browser-axe-db","adapter_sha256":sha(ADAPTER.read_bytes()),
                      "check_id":".:browser","job_id":"browser-job","tool_version":"1.57.0",
                      "tool_sha256":self.native_report["browser_sha256"],"source_sha256":sha(ADAPTER.read_bytes())}
        self.record={**self.e.record,"receipt_id":"browser-receipt","binding":self.browser.copy(),
                     "artifact_sha256":sha(self.native),"exit_code":0}
    def browser_accept(self,artifact=None,expected=None,record=None,revoked=frozenset(),now=None):
        artifact=self.native if artifact is None else artifact
        expected=self.browser if expected is None else expected
        record=self.record if record is None else record
        raw=json.dumps(record,sort_keys=True,separators=(",",":")).encode()
        return accept_fixture(self.store,self.ledger,"research","req",expected,raw,self.e.sign(raw),
                  artifact,self.e.keyring,revoked,now=record["finished_at"] if now is None else now)
    def report(self,ledger=None):
        return build_report(self.store,ledger or self.ledger,"research","req","run-1")
    def test_native_and_compile_in_one_durable_report(self):
        raw=self.e.payload()
        self.assertEqual(accept_fixture(self.store,self.ledger,"research","req",self.e.expected,raw,
            self.e.sign(raw),self.e.artifact,self.e.keyring,frozenset(),now=self.e.record["finished_at"])["status"],"FIXTURE_PASS")
        self.assertEqual(self.browser_accept()["status"],"FIXTURE_PASS")
        report=self.report(EvidenceLedger(self.path))
        self.assertEqual(report["counts"]["fixture_pass"],2)
        self.assertEqual(report["counts"]["target_not_tested"],3)
        self.assertEqual(report["decision"],"NO_GO")
        self.assertIs(report["release_authorized"],False)
        by={x["check_id"]:x for x in report["checks"]}
        self.assertEqual(by[".:browser"]["observations"][0]["adapter_id"],"browser-axe-db")
        self.assertEqual(by[".:syntax"]["observations"][0]["adapter_id"],"python-syntax")
        self.assertIn("browser",by[".:browser"]["observations"][0]["action"].lower())
        self.assertEqual(by[".:review"]["observations"],[])
    def test_signed_mutations_fail_semantics_before_replay_consumption(self):
        def bad(case,mutate):
            data=json.loads(self.native)
            mutate(data)
            raw=json.dumps(data,sort_keys=True,separators=(",",":")).encode()
            record={**self.record,"artifact_sha256":sha(raw)}
            with self.subTest(case=case),self.assertRaisesRegex(EvidenceBlocked,"ARTIFACT_CONTRACT"):
                self.browser_accept(raw,record=record)
        bad("sandbox",lambda x:x["sandbox"].update(adequate=False))
        bad("boundary identity",lambda x:x["boundary"].update(fake=True) or x["boundary"].pop("nonroot"))
        bad("db false green",lambda x:x["database_journeys"][2].update(independent_db_row_count=1))
        bad("axe raw",lambda x:x["accessibility"][1]["raw_report"]["violations"].clear())
        bad("normalized false green",lambda x:x["accessibility"][1]["result"].update(status="PASS"))
        bad("tool identity",lambda x:x.update(browser_sha256="f"*64))
        bad("release override",lambda x:x.update(release_authorized=True))
        self.assertEqual(self.report()["counts"]["fixture_observations"],0)
        self.assertEqual(self.browser_accept()["status"],"FIXTURE_PASS")
    def test_binding_adapter_and_replay(self):
        for field,value in (("check_id",".:syntax"),("adapter_sha256","f"*64),("tenant","other"),("plan_sha256","f"*64)):
            expected={**self.browser,field:value}
            record={**self.record,"binding":expected}
            with self.subTest(field=field),self.assertRaisesRegex(ReportBlocked,"PLAN_BINDING_MISMATCH"):
                self.browser_accept(expected=expected,record=record)
        self.browser_accept()
        with self.assertRaisesRegex(EvidenceBlocked,"EVIDENCE_REPLAY"):
            self.browser_accept()
    def test_tamper_revocation_and_expiry(self):
        with self.assertRaisesRegex(EvidenceBlocked,"ARTIFACT_DIGEST_MISMATCH"):
            self.browser_accept(self.native+b" ")
        with self.assertRaisesRegex(EvidenceBlocked,"REVOKED_RECEIPT"):
            self.browser_accept(revoked={("observer-1","browser-receipt")})
        with self.assertRaisesRegex(EvidenceBlocked,"EVIDENCE_OUTSIDE_WINDOW"):
            self.browser_accept(now=self.record["finished_at"]+301)
        self.assertEqual(self.browser_accept()["status"],"FIXTURE_PASS")
    def test_concurrent_browser_receipt_one_observation(self):
        def call(_):
            try:return self.browser_accept()["status"]
            except EvidenceBlocked as e:return str(e)
        with ThreadPoolExecutor(max_workers=4) as pool:
            self.assertEqual(sorted(pool.map(call,range(4))),["EVIDENCE_REPLAY"]*3+["FIXTURE_PASS"])
        self.assertEqual(self.report()["counts"]["fixture_observations"],1)

if __name__=="__main__":unittest.main()
