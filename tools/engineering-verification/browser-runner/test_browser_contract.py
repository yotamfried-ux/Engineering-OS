import unittest
from browser_contract import classify

EXPECTED=['submit','persisted']
class ContractTests(unittest.TestCase):
    def report(self, outcomes=None, **kw):
        return dict(run_id='fixture-01', cases=outcomes if outcomes is not None else [{'id':x,'status':'PASS'} for x in EXPECTED], **kw)
    def check(self,r,exit_code,status):
        self.assertEqual(classify(r,exit_code,'fixture-01',EXPECTED)['status'],status)
    def test_clean(self): self.check(self.report(),0,'PASS')
    def test_fault(self): self.check(self.report([{'id':'submit','status':'PASS'},{'id':'persisted','status':'FAIL'}]),1,'FAIL')
    def test_missing(self): self.check(self.report([{'id':'submit','status':'PASS'}]),0,'BLOCKED')
    def test_skip(self): self.check(self.report([{'id':'submit','status':'PASS'},{'id':'persisted','status':'SKIPPED'}]),0,'BLOCKED')
    def test_duplicate(self): self.check(self.report([{'id':'submit','status':'PASS'}]*2),0,'BLOCKED')
    def test_false_green(self): self.check(self.report([{'id':'submit','status':'PASS'},{'id':'persisted','status':'FAIL'}]),0,'ERROR')
    def test_crash(self): self.check(self.report(),2,'ERROR')
    def test_wrong_identity(self): self.check(dict(self.report(),run_id='other'),0,'BLOCKED')
    def test_bad_data(self): self.check({'run_id':'fixture-01','cases':None},0,'ERROR')
    def test_empty(self): self.check(self.report([]),0,'BLOCKED')
    def test_no_release_authority(self): self.assertIs(classify(self.report(),0,'fixture-01',EXPECTED)['release_authorized'],False)
if __name__=='__main__': unittest.main()
