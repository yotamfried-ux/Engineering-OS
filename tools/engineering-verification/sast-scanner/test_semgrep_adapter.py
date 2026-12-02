import json
import unittest
from semgrep_adapter import normalize

RULE="eos-fixture-eval"
def report(findings=(),errors=(),scanned=("fixture.py",),skipped=()):
    return json.dumps({"results":[{"check_id":r,"path":"fixture.py","start":{"line":1}} for r in findings],
                       "errors":list(errors),"paths":{"scanned":list(scanned),"skipped":list(skipped)}}).encode()

class Contract(unittest.TestCase):
    def check(self,code,raw,status,reason):
        r=normalize(code,raw)
        self.assertEqual((r["status"],r["reason"]),(status,reason))
        self.assertIs(r["release_authorized"],False)
        return r
    def test_clean(self): self.check(0,report(),"PASS","NO_FINDINGS_IN_RULESET")
    def test_positive(self): self.assertEqual(self.check(1,report([RULE]),"FAIL","FINDINGS")["rule_ids"],[RULE])
    def test_error(self): self.check(2,report(),"ERROR","TOOL_ERROR")
    def test_timeout(self): self.check(124,report(),"ERROR","TOOL_ERROR")
    def test_empty(self): self.check(0,b"","ERROR","INVALID_REPORT")
    def test_bad_json(self): self.check(0,b"{","ERROR","INVALID_REPORT")
    def test_duplicate_keys(self): self.check(0,b'{"results":[],"results":[]}',"ERROR","INVALID_REPORT")
    def test_oversize(self): self.check(0,b" "*1048577,"ERROR","INVALID_REPORT")
    def test_error_report(self): self.check(0,report(errors=[{"type":"ParseError"}]),"ERROR","SCAN_ERRORS")
    def test_bad_errors(self): self.check(0,b'{"results":[],"errors":false,"paths":{"scanned":["fixture.py"]}}',"ERROR","INVALID_REPORT")
    def test_no_scan(self): self.check(0,report(scanned=[]),"ERROR","COVERAGE")
    def test_other_file(self): self.check(0,report(scanned=["other.py"]),"ERROR","COVERAGE")
    def test_skipped(self): self.check(0,report(skipped=[{"path":"fixture.py"}]),"ERROR","COVERAGE")
    def test_unknown_rule(self): self.check(1,report(["unknown"]),"ERROR","INVALID_FINDING")
    def test_inconsistent_exit(self): self.check(0,report([RULE]),"ERROR","EXIT_REPORT_MISMATCH")
    def test_inconsistent_empty(self): self.check(1,report(),"ERROR","EXIT_REPORT_MISMATCH")
    def test_falsy_results(self): self.check(0,b'{"results":false,"errors":[],"paths":{"scanned":["fixture.py"]}}',"ERROR","INVALID_REPORT")

if __name__=="__main__": unittest.main()
