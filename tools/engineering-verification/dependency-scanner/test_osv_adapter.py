import json
import unittest
from osv_adapter import normalize

PKG = {"name":"lodash","version":"4.17.20","ecosystem":"npm"}
ADVISORY = "GHSA-35jh-r3h4-6jhm"

def report(pkg=PKG, ids=()):
    return json.dumps({"results":[{"source":{"path":"package-lock.json","type":"lockfile"},
        "packages":[{"package":pkg,"vulnerabilities":[{"id":v} for v in ids]}]}]}).encode()

class OsvContract(unittest.TestCase):
    def check(self, code, raw, expected, reason):
        result=normalize(code,raw,PKG)
        self.assertEqual(result["status"],expected)
        self.assertEqual(result["reason"],reason)
        self.assertIs(result["release_authorized"],False)
        return result

    def test_clean(self):
        self.check(0,report(),"PASS","NO_FINDINGS_IN_CORPUS")

    def test_finding(self):
        result=self.check(1,report(ids=[ADVISORY]),"FAIL","FINDINGS")
        self.assertEqual(result["advisory_ids"],[ADVISORY])

    def test_no_packages(self):
        self.check(128,b'{"results":[]}',"ERROR","TOOL_ERROR")

    def test_missing_package(self):
        self.check(0,b'{"results":[]}',"ERROR","PACKAGE_COVERAGE")

    def test_wrong_version(self):
        self.check(0,report(dict(PKG,version="4.17.21")),"ERROR","PACKAGE_COVERAGE")

    def test_unknown_exit(self):
        self.check(127,report(),"ERROR","TOOL_ERROR")

    def test_timeout(self):
        self.check(124,report(),"ERROR","TOOL_ERROR")

    def test_empty(self):
        self.check(0,b'',"ERROR","INVALID_REPORT")

    def test_malformed(self):
        self.check(0,b'{',"ERROR","INVALID_REPORT")

    def test_oversized(self):
        self.check(0,b' '*1048577,"ERROR","INVALID_REPORT")

    def test_duplicate_key(self):
        self.check(0,b'{"results":[],"results":[]}',"ERROR","INVALID_REPORT")

    def test_conflicting_pass(self):
        self.check(0,report(ids=[ADVISORY]),"ERROR","EXIT_REPORT_MISMATCH")

    def test_conflicting_fail(self):
        self.check(1,report(),"ERROR","EXIT_REPORT_MISMATCH")

    def test_bad_advisory(self):
        self.check(1,report(ids=["raw text!"]),"ERROR","INVALID_REPORT")

    def test_invalid_empty_vulnerability_field(self):
        for value in (False, "", {}, 0):
            with self.subTest(value=value):
                obj=json.loads(report())
                obj["results"][0]["packages"][0]["vulnerabilities"]=value
                self.check(0,json.dumps(obj).encode(),"ERROR","INVALID_REPORT")

    def test_duplicate_package(self):
        obj=json.loads(report())
        obj["results"][0]["packages"]*=2
        self.check(0,json.dumps(obj).encode(),"ERROR","PACKAGE_COVERAGE")

    def test_unexpected_source(self):
        obj=json.loads(report());obj["results"][0]["source"]["type"]="git"
        self.check(0,json.dumps(obj).encode(),"ERROR","PACKAGE_COVERAGE")

if __name__=="__main__":
    unittest.main()
