import hashlib
import json
import unittest
import tempfile
from pathlib import Path

from feedback_contract.report_intake import append_pending_report, prepare_pending_observation, ReportIneligible
from feedback_contract.ledger import FeedbackLedger
from feedback_contract.test_observation import example


class ReportIntakeTest(unittest.TestCase):
    def fixture(self):
        event=example()
        expected={k:event[k] for k in ("tenant","target","engine_sha","policy_sha256","adapter_sha256",
                                       "run_id","report_version","check_id","finding_code","locator_sha256")}
        report={"schema":event["report_version"],"execution_id":event["run_id"],"target":event["target"],
                "decision":"NO_GO","release_authorized":False,"target_code_executed":False,
                "feedback_provenance":{"engine_sha":event["engine_sha"],"policy_sha256":event["policy_sha256"]},
                "feedback_observations":[{k:event[k] for k in ("check_id","finding_code","locator_sha256",
                                                              "adapter_sha256","severity")}]}
        return report,expected

    def accept(self,data,expected):
        raw=json.dumps(data,separators=(",",":")).encode()
        return prepare_pending_observation(raw,{**expected,"evidence_sha256":hashlib.sha256(raw).hexdigest()})

    def test_digest_bound_observation_stays_pending(self):
        report,expected=self.fixture()
        report["diagnostic"]="arbitrary source snippet not copied"
        out=self.accept(report,expected)
        self.assertEqual(out["label"],"PENDING_REVIEW")
        self.assertFalse(out["release_authorized"])
        self.assertNotIn('snippet',str(out))

    def test_missing_metadata_is_not_backfilled(self):
        report,expected=self.fixture()
        del report["feedback_provenance"]
        with self.assertRaisesRegex(ReportIneligible,"REPORT_FEEDBACK_PROVENANCE_UNAVAILABLE"):
            self.accept(report,expected)

    def test_wrong_bytes_wrong_target_wrong_adapter_do_not_enter(self):
        report,expected=self.fixture()
        with self.assertRaisesRegex(ReportIneligible,"REPORT_EVIDENCE_DIGEST_MISMATCH"):
            prepare_pending_observation(b"{}",{**expected,"evidence_sha256":"f"*64})
        for field,value in [("target",{**report["target"],"tree":"e"*40}),("execution_id","another")]:
            with self.assertRaisesRegex(ReportIneligible,"REPORT_CONTEXT_MISMATCH"):
                self.accept({**report,field:value},expected)
        report["feedback_observations"][0]["adapter_sha256"]="0"*64
        with self.assertRaisesRegex(ReportIneligible,"REPORT_OBSERVATION_UNBOUND"):
            self.accept(report,expected)

    def test_duplicate_locator_and_authority_flags_block(self):
        report,expected=self.fixture()
        report["feedback_observations"].append(dict(report["feedback_observations"][0]))
        with self.assertRaisesRegex(ReportIneligible,"REPORT_OBSERVATION_UNBOUND"):
            self.accept(report,expected)
        report,expected=self.fixture()
        with self.assertRaisesRegex(ReportIneligible,"REPORT_CONTEXT_MISMATCH"):
            self.accept({**report,"release_authorized":True},expected)


    def test_explicit_local_ingest_respects_tenant_and_is_idempotent(self):
        report,expected=self.fixture()
        raw=json.dumps(report).encode()
        expected["evidence_sha256"]=hashlib.sha256(raw).hexdigest()
        with tempfile.TemporaryDirectory() as p:
            ledger=FeedbackLedger(Path(p)/"pending.sqlite")
            with self.assertRaisesRegex(ReportIneligible,"REPORT_TENANT_MISMATCH"):
                append_pending_report(ledger,"other",raw,expected)
            row,added=append_pending_report(ledger,"research",raw,expected)
            self.assertTrue(added)
            self.assertEqual(append_pending_report(ledger,"research",raw,expected),(row,False))
            self.assertEqual(ledger.get("research",row["event_id"])["label"],"PENDING_REVIEW")
