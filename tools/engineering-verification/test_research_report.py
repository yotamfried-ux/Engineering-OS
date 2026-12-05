"""Real signed Git plan, native compiler and durable fixture-report controls."""
import hashlib
import http.client
import json
import os
import sqlite3
import selectors
import subprocess
from pathlib import Path
import sys
import unittest
from concurrent.futures import ThreadPoolExecutor
from threading import Thread
from wsgiref.simple_server import make_server
from research_api import Tenant, research_api
from test_research_api import QuietHandler

from evidence_attestation import EvidenceBlocked, EvidenceLedger
from plan_store import PlanStore
from research_report import ReportBlocked, accept_fixture, build_report
import test_scope_approval as scope
import test_evidence_attestation as evidence


class ReportTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        scope.ScopeApprovalTest.setUpClass()
        cls.addClassCleanup(scope.ScopeApprovalTest.doClassCleanups)

    def setUp(self):
        self.s = scope.ScopeApprovalTest()
        self.addCleanup(self.s.doCleanups)
        self.s.setUp()
        self.e = evidence.EvidenceAttestationTest()
        self.addCleanup(self.e.doCleanups)
        self.e.setUp()
        self.s.policy = json.dumps({"version":"1","profile":"research","checks":{
            "review":{"mode":"manual","critical":True,"required_evidence":["review"]},
            "syntax":{"mode":"native","critical":True,"adapter":"python-syntax",
                      "adapter_sha256":self.e.expected["adapter_sha256"],"required_evidence":["syntax"]}},
            "tiers":{"default":{"baseline":["review"],"capabilities":{"node":["syntax"]}}}},
            sort_keys=True).encode()
        self.s.approval["policy_sha256"] = hashlib.sha256(self.s.policy).hexdigest()
        self.store = PlanStore(self.s.repo / "reports.sqlite3")
        raw = self.s.payload()
        self.plan = self.store.submit("research","req",self.s.mirrors,self.s.policy,raw,
                    self.s.sign(raw),self.s.keyring,frozenset(),now=2000)
        self.db = self.e.workspace / "report-evidence.sqlite3"
        self.ledger = EvidenceLedger(self.db)
        self.bind()

    def bind(self):
        self.e.expected.update(plan_sha256=self.plan.sha256,
            policy_sha256=self.s.approval["policy_sha256"],
            repository=self.s.approval["repository"],commit_sha=self.s.approval["commit"],
            tree_sha=self.s.approval["tree"],check_id=".:syntax")
        self.e.record["binding"] = self.e.expected.copy()

    def accept(self):
        raw = self.e.payload()
        return accept_fixture(self.store,self.ledger,"research","req",self.e.expected,
                raw,self.e.sign(raw),self.e.artifact,self.e.keyring,frozenset(),
                now=self.e.record["finished_at"])

    def report(self, ledger=None, run="run-1"):
        return build_report(self.store,ledger or self.ledger,"research","req",run)

    def test_verified_receipt_visible_after_restart_without_target_pass(self):
        self.assertEqual(self.accept()["status"],"FIXTURE_PASS")
        report = self.report(EvidenceLedger(self.db))
        self.assertEqual(report["decision"],"NO_GO")
        self.assertIs(report["release_authorized"],False)
        self.assertEqual(report["counts"]["target_not_tested"],2)
        rows = {x["check_id"]:x for x in report["checks"]}
        self.assertEqual(rows[".:syntax"]["target_status"],"NOT_TESTED")
        self.assertEqual(rows[".:syntax"]["observations"][0]["status"],"FIXTURE_PASS")
        self.assertEqual(rows[".:review"]["observations"],[])
        self.assertEqual(report,self.report())

    def test_failed_native_compile_is_retained_and_not_overwritten(self):
        self.e.record,self.e.artifact,self.e.expected = self.e.observe(b"def bad(:\n pass\n")
        self.bind()
        self.assertEqual(self.accept()["status"],"FIXTURE_FAIL")
        self.e.record,self.e.artifact,self.e.expected = self.e.observe(self.e.source)
        self.bind()
        self.e.expected["attempt_id"]="attempt-2"
        self.e.record["receipt_id"]="receipt-2"
        self.e.record["binding"]=self.e.expected.copy()
        self.assertEqual(self.accept()["status"],"FIXTURE_PASS")
        rows = {x["check_id"]:x for x in self.report()["checks"]}
        self.assertEqual([x["status"] for x in rows[".:syntax"]["observations"]],["FIXTURE_FAIL","FIXTURE_PASS"])

    def test_wrong_plan_or_check_refused_before_consumption(self):
        for field,value in (("plan_sha256","f"*64),("check_id",".:review"),
                            ("commit_sha","f"*40),("adapter_sha256","f"*64),("tenant","other")):
            original = self.e.expected[field]
            self.e.expected[field]=value
            self.e.record["binding"]=self.e.expected.copy()
            with self.subTest(field=field), self.assertRaisesRegex(ReportBlocked,"PLAN_BINDING_MISMATCH"):
                self.accept()
            self.e.expected[field]=original
        self.e.record["binding"]=self.e.expected.copy()
        self.assertEqual(self.accept()["status"],"FIXTURE_PASS")

    def test_tampered_artifact_and_replay_do_not_add_rows(self):
        raw = self.e.artifact
        self.e.artifact += b" "
        with self.assertRaisesRegex(EvidenceBlocked,"ARTIFACT_DIGEST_MISMATCH"):
            self.accept()
        self.e.artifact=raw
        self.accept()
        with self.assertRaisesRegex(EvidenceBlocked,"EVIDENCE_REPLAY"):
            self.accept()
        self.assertEqual(self.report()["counts"]["fixture_observations"],1)

    def test_missing_plan_and_other_run_have_no_evidence(self):
        self.accept()
        with self.assertRaisesRegex(ReportBlocked,"PLAN_NOT_FOUND"):
            build_report(self.store,self.ledger,"other","req","run-1")
        self.assertEqual(self.report(run="other-run")["counts"]["fixture_observations"],0)

    def test_identical_plan_in_another_request_cannot_claim_observation(self):
        raw = self.s.payload()
        other = self.store.submit("research", "req-2", self.s.mirrors, self.s.policy, raw,
                                  self.s.sign(raw), self.s.keyring, frozenset(), now=2000)
        self.assertEqual(other.sha256, self.plan.sha256)
        self.accept()
        self.assertEqual(self.report()["counts"]["fixture_observations"], 1)
        summary = build_report(self.store, self.ledger, "research", "req-2", "run-1")
        self.assertEqual(summary["counts"]["fixture_observations"], 0)

    def test_legacy_unscoped_observation_is_not_credited_but_replay_stays_blocked(self):
        self.accept()
        with sqlite3.connect(self.db) as conn:
            conn.execute("DROP TABLE fixture_observation_requests")
        self.ledger = EvidenceLedger(self.db)
        self.assertEqual(self.report()["counts"]["fixture_observations"], 0)
        with self.assertRaisesRegex(EvidenceBlocked, "EVIDENCE_REPLAY"):
            self.accept()

    def test_request_routing_storage_failure_rolls_back_observation_and_replay(self):
        with sqlite3.connect(self.db) as conn:
            conn.execute("""CREATE TRIGGER refuse_request_route BEFORE INSERT
                ON fixture_observation_requests BEGIN SELECT RAISE(ABORT,'test'); END""")
        with self.assertRaises(EvidenceBlocked):
            self.accept()
        with sqlite3.connect(self.db) as conn:
            for table in ("consumed_runner_evidence", "verified_fixture_observations",
                          "fixture_observation_requests"):
                self.assertEqual(conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0], 0)
            conn.execute("DROP TRIGGER refuse_request_route")
        self.assertEqual(self.accept()["status"], "FIXTURE_PASS")
        self.assertEqual(self.report()["counts"]["fixture_observations"], 1)

    def test_concurrent_duplicate_keeps_one_durable_observation(self):
        def attempt(_):
            try:
                return self.accept()["status"]
            except EvidenceBlocked as exc:
                return str(exc)
        with ThreadPoolExecutor(max_workers=4) as pool:
            self.assertEqual(sorted(pool.map(attempt,range(4))),["EVIDENCE_REPLAY"]*3+["FIXTURE_PASS"])
        self.assertEqual(self.report()["counts"]["fixture_observations"],1)


    def test_report_http_tenant_boundary_and_read_only(self):
        self.accept()
        tenants = {hashlib.sha256(token.encode()).hexdigest(): Tenant(
            tenant, self.s.mirrors,self.s.policy,self.s.keyring,frozenset())
            for tenant,token in (("research","a"*32),("other","b"*32))}
        app = research_api(self.store,tenants,evidence_ledger=self.ledger)
        server = make_server("127.0.0.1",0,app,handler_class=QuietHandler)
        self.addCleanup(server.server_close)
        worker=Thread(target=server.serve_forever,kwargs={"poll_interval":0.01})
        worker.start()
        self.addCleanup(worker.join,2)
        self.addCleanup(server.shutdown)
        route="/v1/plans/req/reports/run-1"
        def call(method,path,token=None):
            conn=http.client.HTTPConnection("127.0.0.1",server.server_port,timeout=3)
            try:
                conn.request(method,path,headers={"Authorization":"Bearer "+token} if token else {})
                res=conn.getresponse()
                self.assertEqual(res.getheader("Cache-Control"),"no-store")
                return res.status,json.loads(res.read())
            finally:
                conn.close()
        self.assertEqual(call("GET",route)[0],401)
        self.assertEqual(call("GET",route,"b"*32)[0],404)
        self.assertEqual(call("GET",route,"a"*32),(200,self.report()))
        self.assertEqual(call("POST",route,"a"*32)[0],405)
        self.assertEqual(call("GET",route+"?tenant=other","a"*32)[0],400)
        status, empty = call("GET","/v1/plans/req/reports/other-run","a"*32)
        self.assertEqual(status,200)
        self.assertEqual(empty["counts"]["fixture_observations"],0)

    def test_storage_failure_rolls_back_replay_consumption(self):
        with sqlite3.connect(self.db) as conn:
            conn.execute("""CREATE TRIGGER refuse_fixture_result BEFORE INSERT
            ON verified_fixture_observations BEGIN SELECT RAISE(ABORT,'test'); END""")
        with self.assertRaises(EvidenceBlocked):
            self.accept()
        self.assertEqual(self.report()["counts"]["fixture_observations"],0)
        with sqlite3.connect(self.db) as conn:
            self.assertEqual(conn.execute("SELECT COUNT(*) FROM consumed_runner_evidence").fetchone()[0],0)
            conn.execute("DROP TRIGGER refuse_fixture_result")
        self.assertEqual(self.accept()["status"],"FIXTURE_PASS")

    def test_corrupted_observation_fails_closed(self):
        self.accept()
        with sqlite3.connect(self.db) as conn:
            conn.execute("UPDATE verified_fixture_observations SET payload=?", (b'{}',))
        with self.assertRaisesRegex(EvidenceBlocked,"STORED_OBSERVATION_INVALID"):
            self.report()



    def test_standard_launcher_serves_same_persisted_report_after_restart(self):
        self.accept()
        self.db.chmod(0o600)
        plan_db=self.s.repo / "reports.sqlite3"
        plan_db.chmod(0o600)
        config=self.e.workspace / "report-service.json"
        (self.e.workspace / "policy.json").write_bytes(self.s.policy)
        token="r"*40
        config.write_text(json.dumps({"schema_version":1,"tenants":{"research":{
            "token_sha256":[hashlib.sha256(token.encode()).hexdigest()],
            "policy":"policy.json","issuer_keys":{"owner-1":self.s.keyring["owner-1"].hex()},
            "mirrors":[{"repository":self.s.approval["repository"],"issuer":"owner-1",
                        "git_dir":str(self.s.repo / ".git")}],"revoked":[]}}}))
        server=Path(__file__).with_name("research_server.py")
        command=[sys.executable,"-B",str(server),"--config",str(config),"--database",
                 str(plan_db),"--evidence-database",str(self.db),"--port","0"]
        check=subprocess.run(command+["--check"],capture_output=True,text=True,timeout=4)
        self.assertEqual(check.returncode,0,check.stderr)
        for _ in range(2):
            proc=subprocess.Popen(command,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True)
            try:
                with selectors.DefaultSelector() as sel:
                    sel.register(proc.stdout,selectors.EVENT_READ)
                    self.assertTrue(sel.select(4),"research launcher did not start")
                ready=json.loads(proc.stdout.readline())
                self.assertEqual(ready["host"],"127.0.0.1")
                conn=http.client.HTTPConnection("127.0.0.1",ready["port"],timeout=3)
                try:
                    conn.request("GET","/v1/plans/req/reports/run-1",
                                 headers={"Authorization":"Bearer "+token})
                    response=conn.getresponse()
                    self.assertEqual(response.status,200)
                    observed=json.loads(response.read())
                    self.assertEqual(observed,self.report())
                    proof=os.environ.get("EOS_REPORT_PROOF_PATH")
                    if proof:
                        data=json.dumps(observed,sort_keys=True,indent=2).encode()+b"\n"
                        path=Path(proof)
                        if path.exists():
                            self.assertEqual(path.read_bytes(),data)
                        else:
                            with path.open("xb") as target:
                                target.write(data)
                finally:
                    conn.close()
            finally:
                proc.terminate()
                try:
                    proc.communicate(timeout=3)
                except subprocess.TimeoutExpired:
                    proc.kill()
                    proc.communicate(timeout=3)

if __name__ == "__main__":
    unittest.main()
