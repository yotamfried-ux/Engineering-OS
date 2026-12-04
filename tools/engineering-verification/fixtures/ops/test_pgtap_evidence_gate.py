import unittest
from pgtap_evidence_gate import admit, EvidenceBlocked

GOOD = "a.sql .. ok\nb.sql .. ok\nFiles=2, Tests=9, 1 wallclock secs\nResult: PASS\n"

def gate(log=GOOD, code=0, files=2, tests=9):
    return admit(code, log, expected_files=files, expected_tests=tests)


class GateTest(unittest.TestCase):
    def test_exact_counts_and_captured_status_are_required(self):
        self.assertEqual(gate(), {"evidence": "PGTAP_SUMMARY_COMPLETE",
                                  "files": 2, "tests": 9, "release_authorized": False})

    def test_swallowed_failure_detected_when_real_exit_is_preserved(self):
        for code in (1, 126, 130, None, True):
            with self.subTest(code=code), self.assertRaisesRegex(EvidenceBlocked, "EXIT"):
                gate(code=code)

    def test_incomplete_log_and_counts(self):
        for log in ("a.sql .. ok", GOOD.replace("Tests=9", "Tests=8"), GOOD + GOOD, ""):
            with self.subTest(log=log), self.assertRaises(EvidenceBlocked):
                gate(log=log)

    def test_failure_even_if_pass_marker_is_present(self):
        for log in (GOOD+"    not ok 5 - a broken check", GOOD+"Result: FAIL", GOOD+"Bail out!", GOOD+"ok 9 # SKIP unsupported", GOOD+"ok 9 # TODO pending"):
            with self.subTest(log=log), self.assertRaisesRegex(EvidenceBlocked, "FAILURE"):
                gate(log=log)

    def test_no_intended_counts_no_credit(self):
        for files, tests in ((0,0),(None,9),(2,1),(True,4)):
            with self.subTest(files=files, tests=tests), self.assertRaisesRegex(EvidenceBlocked, "EXPECTATIONS"):
                gate(files=files, tests=tests)
