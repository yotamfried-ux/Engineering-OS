"""Independent labels for the offline profile; native controls run, not mocks."""
import unittest
from profile_rehearsal import adjudicate, baseline


class ProfileRehearsalTest(unittest.TestCase):
    def test_native_controls_match_frozen_labels(self):
        truth = {
            "clean": ("FIXTURE_PASS", [], []),
            "late-row": ("FIXTURE_FAIL", ["restore"], []),
            "misrouted": ("FIXTURE_FAIL", ["preview"], []),
            "missing-preview": ("FIXTURE_BLOCKED", [], ["preview"]),
            "restore-fail-and-preview-missing": ("FIXTURE_BLOCKED", ["restore"], ["preview"]),
        }
        got = baseline()
        self.assertEqual(got["scope"], "SYNTHETIC_NATIVE_REHEARSAL_ONLY")
        self.assertEqual(set(got["cases"]), set(truth))
        for k, (state, faults, blocked) in truth.items():
            with self.subTest(k=k):
                r = got["cases"][k]
                self.assertEqual((r["fixture_result"],r["observed_failures"],r["blocked"]), (state,faults,blocked))
                self.assertEqual(r["target_status"],"NOT_TESTED")
                self.assertIs(r["release_authorized"],False)
                self.assertEqual(r["coverage_credit"],0)

    def test_unknown_evidence_rejected(self):
        with self.assertRaisesRegex(ValueError,"UNEXPECTED"):
            adjudicate({"target":"PASS"})

    def test_claimed_target_pass_rejected(self):
        with self.assertRaisesRegex(ValueError,"INVALID"):
            adjudicate({"preview":"TARGET_PASS"})

    def test_reordering_observations_does_not_change_output(self):
        self.assertEqual(adjudicate({"restore":"FAIL","preview":"PASS"}),
                         adjudicate({"preview":"PASS","restore":"FAIL"}))

    def test_blocked_keeps_existing_failure(self):
        r = adjudicate({"restore":"FAIL","preview":"BLOCKED"})
        self.assertEqual(r["observed_failures"],["restore"])
        self.assertEqual(r["fixture_result"],"FIXTURE_BLOCKED")


if __name__ == "__main__":
    unittest.main(verbosity=2)
