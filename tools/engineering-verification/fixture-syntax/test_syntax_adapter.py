import hashlib
import unittest
from syntax_adapter import MAX_BYTES, scan


class SyntaxAdapterTests(unittest.TestCase):
    def test_clean(self):
        source = b"def add(a, b):\n    return a + b\n"
        result = scan(source)
        self.assertEqual(result["status"], "PASS")
        self.assertEqual(result["source_sha256"], hashlib.sha256(source).hexdigest())
        self.assertEqual(result["executed"], 1)
        self.assertFalse(result["release_authorized"])

    def test_bad_syntax(self):
        result = scan(b"def broken(:\n    pass\n")
        self.assertEqual((result["status"], result["reason"], result["line"]), ("FAIL", "SYNTAX_ERROR", 1))

    def test_compile_only_semantic_error(self):
        self.assertEqual(scan(b"return 1\n")["status"], "FAIL")

    def test_never_executes_target(self):
        self.assertEqual(scan(b"raise RuntimeError('must not execute')\n")["status"], "PASS")

    def test_invalid_encoding(self):
        self.assertEqual(scan(b"# coding: nonexistent\npass\n")["status"], "FAIL")

    def test_nul(self):
        self.assertEqual(scan(b"x = 1\x00\n")["status"], "FAIL")

    def test_oversized(self):
        self.assertEqual(scan(b" " * (MAX_BYTES + 1))["status"], "BLOCKED")

    def test_empty(self):
        self.assertEqual(scan(b"")["status"], "BLOCKED")

    def test_invalid_type(self):
        self.assertEqual(scan("print(1)")["status"], "BLOCKED")

    def test_redacted_error(self):
        result = scan(b"private_canary = (\n")
        self.assertNotIn("private_canary", str(result))
        self.assertEqual(result["status"], "FAIL")

    def test_deterministic(self):
        self.assertEqual(scan(b"x = 1\n"), scan(b"x = 1\n"))


if __name__ == "__main__":
    unittest.main()
