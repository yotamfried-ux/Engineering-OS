import unittest
from build_contract import evaluate
class BuildContractTest(unittest.TestCase):
    def test_positive_and_negative(self):
        self.assertEqual(evaluate([{"case":"build-clean","exit":0,"artifact":True,"diagnostic":False},{"case":"build-invalid","exit":1,"artifact":False,"diagnostic":True}]),"FIXTURE_VERIFIED")
    def test_false_green(self):
        good=[{"case":"build-clean","exit":0,"artifact":True,"diagnostic":False},{"case":"build-invalid","exit":1,"artifact":False,"diagnostic":True}]
        for key,val in [("exit",0),("diagnostic",False),("artifact",True)]:
            rows=[dict(x) for x in good];rows[1][key]=val
            self.assertEqual(evaluate(rows),"BLOCKED")
        self.assertEqual(evaluate(good[:1]),"BLOCKED")
        rows=[dict(x) for x in good];rows[0]["artifact"]=False
        self.assertEqual(evaluate(rows),"BLOCKED")
        rows=[dict(x) for x in good];rows[0]["exit"]=False
        self.assertEqual(evaluate(rows),"BLOCKED")
