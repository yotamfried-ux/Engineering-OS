import unittest
from db_contract import validate
CLEAN="1..2\nok 1 - tenant a sees own only\nok 2 - tenant b sees own only\n"
BAD="1..2\nnot ok 1 - tenant a sees own only\nnot ok 2 - tenant b sees own only\n"
class DbContractTest(unittest.TestCase):
    def test_native_clean_and_fault(self):
        self.assertEqual(validate("clean",CLEAN,0),"FIXTURE_PASS")
        self.assertEqual(validate("leak",BAD,0),"FIXTURE_FAIL")
    def test_fail_closed(self):
        for raw,code in [(CLEAN,1),("",0),(CLEAN.replace("ok 2","ok 1"),0),(CLEAN+"ok 3 - unexpected\n",0),(CLEAN.replace("ok 2","ok 2 # SKIP"),0),(CLEAN.replace("1..2","1..3"),0),(CLEAN.replace("tenant b","tenant c"),0)]:
            with self.subTest(raw=raw,code=code):self.assertEqual(validate("clean",raw,code),"BLOCKED")
        self.assertEqual(validate("leak",CLEAN,0),"BLOCKED")
