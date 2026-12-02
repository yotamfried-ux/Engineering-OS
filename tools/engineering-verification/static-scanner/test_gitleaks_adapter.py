import unittest
from gitleaks_adapter import normalize

class NormalizerTests(unittest.TestCase):
    def test_clean(self):
        self.assertEqual(normalize(0, b"[]")["status"], "PASS")

    def test_finding(self):
        result = normalize(10, b'[{"RuleID":"fixture","StartLine":1,"Secret":"canary"}]')
        self.assertEqual((result["status"], result["findings"]), ("FAIL", 1))
        self.assertNotIn("canary", str(result))
        self.assertEqual(result["rule_ids"], ["fixture"])

    def test_missing_report(self):
        self.assertEqual(normalize(0, b"")["status"], "ERROR")

    def test_malformed(self):
        self.assertEqual(normalize(0, b"{")["status"], "ERROR")

    def test_error_exit(self):
        self.assertEqual(normalize(1, b"[]")["reason"], "TOOL_ERROR")

    def test_timeout_exit(self):
        self.assertEqual(normalize(124, b"[]")["status"], "ERROR")

    def test_wrong_shape(self):
        self.assertEqual(normalize(0, b"{}")["status"], "ERROR")

    def test_missing_rule(self):
        self.assertEqual(normalize(10, b'[{"StartLine":1}]')["status"], "ERROR")

    def test_invalid_rule_id(self):
        self.assertEqual(normalize(10, b'[{"RuleID":"raw output!","StartLine":1}]')["status"], "ERROR")

    def test_bad_line(self):
        self.assertEqual(normalize(10, b'[{"RuleID":"fixture","StartLine":0}]')["status"], "ERROR")

    def test_contradictory_success(self):
        self.assertEqual(normalize(0, b'[{"RuleID":"fixture","StartLine":1}]')["reason"], "EXIT_REPORT_MISMATCH")

    def test_contradictory_failure(self):
        self.assertEqual(normalize(10, b"[]")["reason"], "EXIT_REPORT_MISMATCH")

    def test_oversized(self):
        self.assertEqual(normalize(0, b" "*65537)["status"], "ERROR")

    def test_no_authority(self):
        self.assertFalse(normalize(0, b"[]")["release_authorized"])

if __name__ == "__main__":
    unittest.main()
