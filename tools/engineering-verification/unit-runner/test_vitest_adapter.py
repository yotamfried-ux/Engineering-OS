import json
import unittest
from vitest_adapter import normalize

NAMES=("allows available slot","rejects overlapping slot","rejects invalid duration")
def report(statuses=("passed","passed","passed")):
    return json.dumps({"numTotalTests":len(statuses),
      "numPassedTests":statuses.count("passed"),"numFailedTests":statuses.count("failed"),
      "numPendingTests":statuses.count("pending"),"numTodoTests":statuses.count("todo"),
      "success":all(s=="passed" for s in statuses),
      "testResults":[{"name":"/tmp/fixture/booking.test.js","assertionResults":[
        {"fullName":name,"status":status} for name,status in zip(NAMES,statuses)]}]}).encode()
class Contract(unittest.TestCase):
    def check(self,code,raw,status,reason):
        r=normalize(code,raw,NAMES)
        self.assertEqual((r["status"],r["reason"]),(status,reason))
        self.assertIs(r["release_authorized"],False)
        return r
    def test_pass(self): self.check(0,report(),"PASS","ALL_EXPECTED_TESTS_PASSED")
    def test_fail(self): self.check(1,report(("passed","failed","passed")),"FAIL","ASSERTION_FAILURE")
    def test_pending(self): self.check(0,report(("passed","pending","passed")),"BLOCKED","INCOMPLETE_EXECUTION")
    def test_todo(self): self.check(0,report(("passed","todo","passed")),"BLOCKED","INCOMPLETE_EXECUTION")
    def test_empty_suite(self): self.check(0,report(()),"BLOCKED","TEST_COVERAGE")
    def test_missing_test(self): self.check(0,report(("passed","passed")),"BLOCKED","TEST_COVERAGE")
    def test_timeout(self): self.check(124,report(),"ERROR","TOOL_ERROR")
    def test_bad_exit(self): self.check(2,report(),"ERROR","TOOL_ERROR")
    def test_bad_json(self): self.check(0,b"{","ERROR","INVALID_REPORT")
    def test_missing_report(self): self.check(0,b"","ERROR","INVALID_REPORT")
    def test_duplicate_key(self): self.check(0,b'{"success":true,"success":false}',"ERROR","INVALID_REPORT")
    def test_oversized(self): self.check(0,b" "*1048577,"ERROR","INVALID_REPORT")
    def test_false_green(self): self.check(0,report(("passed","failed","passed")),"ERROR","EXIT_REPORT_MISMATCH")
    def test_wrong_exit(self): self.check(1,report(),"ERROR","EXIT_REPORT_MISMATCH")
    def mutate(self,fn,reason,status="ERROR"):
        obj=json.loads(report());fn(obj);self.check(0,json.dumps(obj).encode(),status,reason)
    def test_wrong_count(self): self.mutate(lambda o:o.update(numPassedTests=2),"COUNT_MISMATCH")
    def test_bool_count(self): self.mutate(lambda o:o.update(numTodoTests=False),"COUNT_MISMATCH")
    def test_wrong_name(self): self.mutate(lambda o:o["testResults"][0]["assertionResults"][1].update(fullName="other"),"TEST_COVERAGE","BLOCKED")
    def test_duplicate_test(self): self.mutate(lambda o:o["testResults"][0]["assertionResults"][1].update(fullName=NAMES[0]),"TEST_COVERAGE","BLOCKED")
    def test_wrong_file(self): self.mutate(lambda o:o["testResults"][0].update(name="/tmp/fixture/other.test.js"),"TEST_COVERAGE","BLOCKED")
    def test_bad_status(self): self.mutate(lambda o:o["testResults"][0]["assertionResults"][0].update(status="unknown"),"INVALID_REPORT")
    def test_success_mismatch(self): self.mutate(lambda o:o.update(success=False),"EXIT_REPORT_MISMATCH")
if __name__=="__main__": unittest.main()
