import unittest
from copy import deepcopy

from .accounting import evaluate

H = "a" * 64
Q = "b" * 64
ORACLE = [{"input_id":"clip-1","expected":"OUTPUT","identity_id":"athlete-a",
           "start_ms":100,"end_ms":500,"tolerance_ms":20},
          {"input_id":"clip-2","expected":"REJECTED","reason":"NO_SUBJECT"}]
EVENTS = [{"input_id":"clip-1","state":"OUTPUT","output_id":"out-1"},
          {"input_id":"clip-2","state":"REJECTED","reason":"NO_SUBJECT"}]
OUTPUTS = [{"output_id":"out-1","input_id":"clip-1","sha256":H,
            "identity_id":"athlete-a","start_ms":100,"end_ms":500}]


class AccountingTest(unittest.TestCase):
    def evaluate(self, *, oracle=ORACLE, events=EVENTS, outputs=OUTPUTS, observed=None,
                 complete=True):
        return evaluate(oracle, events, outputs, {"out-1":H} if observed is None else observed,
                        complete=complete)

    def test_clean_complete(self):
        report = self.evaluate()
        self.assertEqual(report["status"], "PASS")
        self.assertFalse(report["release_authorized"])

    def test_missing_oracle_and_partial_capture_explicitly_block(self):
        self.assertEqual(self.evaluate(oracle=[])["status"], "BLOCKED")
        self.assertEqual(self.evaluate(complete=False)["status"], "BLOCKED")

    def test_missing_output_only_failed_when_capture_complete(self):
        report = self.evaluate(outputs=[])
        self.assertIn("MISSING_OUTPUT", {x["code"] for x in report["findings"]})
        self.assertEqual(report["status"], "FAIL")

    def test_wrong_identity_timing_and_bytes(self):
        out = [{**OUTPUTS[0], "sha256":Q,"identity_id":"athlete-b","end_ms":530}]
        report = self.evaluate(outputs=out)
        self.assertEqual(report["status"], "FAIL")
        self.assertEqual({x["code"] for x in report["findings"]},
                         {"IDENTITY_MISMATCH","INTERVAL_MISMATCH","SHA256_MISMATCH"})

    def test_duplicate_and_orphan_outputs(self):
        new = [{**OUTPUTS[0],"output_id":"out-2"}, {**OUTPUTS[0],"output_id":"out-3","input_id":"clip-3"}]
        report = self.evaluate(outputs=OUTPUTS+new, observed={"out-1":H,"out-2":H,"out-3":H})
        self.assertEqual(report["status"], "FAIL")
        self.assertTrue({"DUPLICATE_OUTPUT_FOR_INPUT","ORPHAN_OUTPUT"}.issubset(
            {x["code"] for x in report["findings"]}))

    def test_missing_reason_is_failure(self):
        report = self.evaluate(events=[EVENTS[0],{"input_id":"clip-2","state":"REJECTED"}])
        self.assertEqual(report["status"], "FAIL")
        self.assertIn("REJECTION_REASON_MISMATCH",{x["code"] for x in report["findings"]})

    def test_claimed_hash_is_not_self_verifying(self):
        self.assertEqual(self.evaluate(observed={})["status"], "BLOCKED")

    def test_known_failure_not_hidden_by_missing_bytes(self):
        report = self.evaluate(outputs=[{**OUTPUTS[0],"identity_id":"athlete-b"}],observed={})
        self.assertEqual(report["status"], "FAIL")
        self.assertIn("ARTIFACT_NOT_OBSERVED", {x["code"] for x in report["blockers"]})

    def test_incomplete_declaration_does_not_certify(self):
        oracle = deepcopy(ORACLE)+[deepcopy(ORACLE[0])]
        self.assertEqual(self.evaluate(oracle=oracle)["status"],"BLOCKED")
        self.assertEqual(self.evaluate(complete=1)["status"],"BLOCKED")


if __name__ == "__main__":
    unittest.main()
