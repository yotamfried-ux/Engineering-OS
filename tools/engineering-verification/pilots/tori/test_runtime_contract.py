import unittest
from runtime_contract import summarize
class RuntimeContractTest(unittest.TestCase):
    def test_exact_controls(self):
        rows=[{"case":k,"exit":e,"diagnostic":d} for k,e,d in [("types-clean",0,True),("types-invalid",2,True),("lint-clean",0,True),("lint-invalid",1,True),("unit-clean",0,True),("unit-mutant",1,True)]]
        self.assertEqual(summarize(rows),"FIXTURE_VERIFIED")
        for i in range(len(rows)):
            bad=[dict(v) for v in rows];bad[i]["diagnostic"]=False
            self.assertEqual(summarize(bad),"BLOCKED")
        self.assertEqual(summarize(rows[:-1]),"BLOCKED")
        self.assertEqual(summarize(rows+[rows[0]]),"BLOCKED")
        bad=[dict(v) for v in rows];bad[1]["exit"]=0
        self.assertEqual(summarize(bad),"BLOCKED")
    def test_no_boolean_or_unknown(self):
        self.assertEqual(summarize([{"case":"types-clean","exit":False,"diagnostic":True}]),"BLOCKED")
