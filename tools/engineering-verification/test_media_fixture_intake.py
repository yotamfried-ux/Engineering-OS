"""Fixture-only signed media package through actual local research collector."""
import base64
import hashlib
import http.client
import json
import os
import shutil
import subprocess
import threading
import unittest
from pathlib import Path
from wsgiref.simple_server import make_server

import test_scope_approval as scope
import test_evidence_attestation as evidence
import processing_contract.test_native_observation as native
from processing_contract.bundle import adapter_digest
from processing_contract.test_accounting import ORACLE, EVENTS, OUTPUTS
from admitted_fixture import AdmissionBlocked, FixtureAdmissions
from collector_api import Collector, collector_api
from evidence_attestation import EvidenceBlocked, EvidenceLedger
from plan_store import PlanStore
from research_api import Tenant, research_api
from research_report import build_report
from test_research_api import QuietHandler


def canonical(data):
    return json.dumps(data,sort_keys=True,separators=(",",":"),allow_nan=False).encode()


def sha(data):
    return hashlib.sha256(data).hexdigest()


def b64(data):
    return base64.b64encode(data).decode()


class MediaFixtureIntakeTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        scope.ScopeApprovalTest.setUpClass()
        cls.addClassCleanup(scope.ScopeApprovalTest.doClassCleanups)
        cls.media=native.NativeObservationTest("test_native_duration_matches_declared_interval")
        cls.addClassCleanup(cls.media.doClassCleanups)
        cls.media.setUpClass()
        version_line=subprocess.check_output(["ffprobe","-version"],text=True,timeout=5).splitlines()[0]
        cls.tool_version=version_line.split()[2].replace("+","_")
        cls.tool_digest=sha(Path(shutil.which("ffprobe")).read_bytes())

    def setUp(self):
        self.s=scope.ScopeApprovalTest()
        self.addCleanup(self.s.doCleanups)
        self.s.setUp()
        self.e=evidence.EvidenceAttestationTest()
        self.addCleanup(self.e.doCleanups)
        self.e.setUp()
        self.adapter_digest=adapter_digest()
        self.s.policy=canonical({"version":"1","profile":"research","checks":{
            "media":{"mode":"native","critical":True,"adapter":"processing-media-fixture",
                     "adapter_sha256":self.adapter_digest,"required_evidence":["native-duration"]}},
            "tiers":{"default":{"baseline":["media"],"capabilities":{"node":["media"]}}}})
        self.s.approval["policy_sha256"]=sha(self.s.policy)
        self.store=PlanStore(self.e.workspace/"plans.sqlite")
        raw=self.s.payload()
        self.plan=self.store.submit("research","req",self.s.mirrors,self.s.policy,raw,self.s.sign(raw),
                                    self.s.keyring,frozenset(),now=2000)
        self.db=self.e.workspace/"admission.sqlite"
        self.a=FixtureAdmissions(self.db,self.store)
        self.now=self.e.record["finished_at"]
        self.binding={**self.e.expected,"plan_sha256":self.plan.sha256,
            "policy_sha256":self.s.approval["policy_sha256"],"check_id":".:media",
            "repository":self.s.approval["repository"],"commit_sha":self.s.approval["commit"],
            "tree_sha":self.s.approval["tree"],"adapter_id":"processing-media-fixture",
            "adapter_sha256":self.adapter_digest,
            "tool_sha256":self.tool_digest,"tool_version":self.tool_version}

    def package(self, *, mismatched=False):
        data,tool=self.media.data,self.media.tool
        frame_end=420 if mismatched else 500
        source={"oracle":[{**ORACLE[0],"end_ms":frame_end},ORACLE[1]],"duration_tolerance_ms":20}
        package={"schema_version":1,"scope":"self-authored media fixture only",
            "tool_version":self.binding["tool_version"],"source":source,"complete":True,"events":EVENTS,
            "outputs":[{**OUTPUTS[0],"sha256":sha(data),"end_ms":frame_end}],
            "observations":[{"output_id":"out-1","artifact_b64":b64(data),
                             "probe_stdout_b64":b64(tool.stdout),"probe_exit_code":tool.returncode}]}
        self.binding["source_sha256"]=sha(canonical(source))
        return package

    def request(self, raw, *, exit_code=0, register=True, **overrides):
        binding=self.binding.copy()
        if register:
            self.a.register(tenant="research",request_id="req",binding=binding,
                            artifact_sha256=sha(raw),now=self.now,expires_at=self.now+60)
        rec={**self.e.record,"binding":binding,"exit_code":exit_code,"artifact_sha256":sha(raw)}
        payload=canonical(rec)
        return {"tenant":"research","request_id":"req","run_id":"run-1","check_id":".:media",
                "attempt_id":"attempt-1","payload":payload,"signature":self.e.sign(payload),
                "artifact":raw,"public_keys":self.e.keyring,"revoked":frozenset(),"ledger":self.e.ledger,
                "now":self.now,**overrides}

    def test_frozen_native_bytes_pass_through_collector_and_persist_as_fixture_only(self):
        args=self.request(canonical(self.package()))
        read,write="r"*40,"w"*40
        app=research_api(self.store,{sha(read.encode()):Tenant("research",self.s.mirrors,self.s.policy,
                          self.s.keyring,frozenset())},evidence_ledger=self.e.ledger)
        app=collector_api(app,self.a,self.e.ledger,{sha(write.encode()):Collector(
            "research",self.e.keyring,frozenset())},clock=lambda:self.now)
        with make_server("127.0.0.1",0,app,handler_class=QuietHandler) as server:
            t=threading.Thread(target=server.serve_forever,kwargs={"poll_interval":0.02})
            t.start()
            try:
                obj={k:args[k] for k in ("request_id","run_id","check_id","attempt_id")}
                obj.update({"receipt":b64(args["payload"]),"signature":b64(args["signature"]),
                            "artifact":b64(args["artifact"])})
                def call(method,path,token,body=None):
                    c=http.client.HTTPConnection("127.0.0.1",server.server_port,timeout=4)
                    try:
                        c.request(method,path,body,{"Authorization":"Bearer "+token,
                                  "Content-Type":"application/json"})
                        r=c.getresponse()
                        return r.status,json.loads(r.read())
                    finally:c.close()
                self.assertEqual(call("POST","/v1/fixture-evidence",read,canonical(obj))[0],401)
                self.assertEqual(call("POST","/v1/fixture-evidence",write,canonical(obj))[1]["status"],"FIXTURE_PASS")
                self.assertEqual(call("POST","/v1/fixture-evidence",write,canonical(obj))[0],409)
                status,data=call("GET","/v1/plans/req/reports/run-1",read)
            finally:
                server.shutdown();t.join(2)
        self.assertEqual(status,200)
        self.assertEqual(data,build_report(self.store,EvidenceLedger(self.e.workspace/"evidence.sqlite3"),
                                          "research","req","run-1"))
        self.assertEqual(data["counts"]["fixture_pass"],1)
        self.assertEqual(data["checks"][0]["target_status"],"NOT_TESTED")
        self.assertEqual(data["checks"][0]["observations"][0]["adapter_id"],"processing-media-fixture")
        self.assertIs(data["release_authorized"],False)
        proof=os.environ.get("EOS_MEDIA_INTAKE_PROOF")
        if proof:
            p=Path(proof)
            with p.open("xb") as outfile:
                outfile.write(canonical(data)+b"\n")

    def test_native_mismatch_retained_as_signed_fixture_failure(self):
        args=self.request(canonical(self.package(mismatched=True)),exit_code=1)
        self.assertEqual(self.a.accept(**args)["status"],"FIXTURE_FAIL")
        self.assertEqual(build_report(self.store,self.e.ledger,"research","req","run-1")[
                         "counts"]["fixture_fail"],1)

    def test_native_mismatch_cannot_be_signed_as_success(self):
        args=self.request(canonical(self.package(mismatched=True)),exit_code=0)
        with self.assertRaisesRegex(EvidenceBlocked,"ARTIFACT_CONTRACT"):
            self.a.accept(**args)
        self.assertEqual(build_report(self.store,self.e.ledger,"research","req","run-1")[
                         "counts"]["fixture_observations"],0)

    def test_changed_oracle_even_with_matching_artifact_digest_is_rejected(self):
        pkg=self.package()
        pkg["source"]["duration_tolerance_ms"]=100
        with self.assertRaisesRegex(EvidenceBlocked,"ARTIFACT_CONTRACT"):
            self.a.accept(**self.request(canonical(pkg)))

    def test_missing_observation_is_not_a_success_or_fixture_fail(self):
        pkg=self.package()
        pkg["observations"]=[]
        with self.assertRaisesRegex(EvidenceBlocked,"ARTIFACT_CONTRACT"):
            self.a.accept(**self.request(canonical(pkg)))

    def test_probe_exit_must_be_native_success(self):
        pkg=self.package()
        pkg["observations"][0]["probe_exit_code"]=1
        with self.assertRaisesRegex(EvidenceBlocked,"ARTIFACT_CONTRACT"):
            self.a.accept(**self.request(canonical(pkg)))

    def test_duplicate_observation_ids_are_invalid(self):
        pkg=self.package()
        pkg["observations"].append(dict(pkg["observations"][0]))
        with self.assertRaisesRegex(EvidenceBlocked,"ARTIFACT_CONTRACT"):
            self.a.accept(**self.request(canonical(pkg)))

    def test_admission_owns_digest_and_request_context(self):
        raw=canonical(self.package())
        self.request(raw)
        with self.assertRaisesRegex(AdmissionBlocked,"ADMISSION_NOT_FOUND"):
            self.a.accept(**self.request(raw,register=False,request_id="other"))
        with self.assertRaisesRegex(AdmissionBlocked,"ADMITTED_ARTIFACT_MISMATCH"):
            self.a.accept(**self.request(raw+b" ",register=False))
        self.assertEqual(self.a.accept(**self.request(raw,register=False))["status"],"FIXTURE_PASS")
