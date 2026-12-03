import unittest
from traceability import references,TraceabilityBlocked
class TraceabilityTest(unittest.TestCase):
    def test_explicit_references_not_proof(self):
        data=references("tests/e2e/booking.spec.ts",b"// BKG-02 and BKG-04\n test('BKG-02 race',()=>{})\n// BKG-020 should not match\n",{"BKG-02","BKG-04"})
        self.assertEqual([(x["scenario"],x["line"]) for x in data],[("BKG-02",1),("BKG-04",1),("BKG-02",2)])
        self.assertTrue(all(x["state"]=="CANDIDATE_REFERENCE_ONLY" for x in data))
    def test_documentation_and_unknown_not_counted(self):
        self.assertEqual(references("docs/04-scenarios-catalog.md",b"BKG-02",{"BKG-02"}),[])
        self.assertEqual(references("src/lib/booking.test.ts",b"OTHER-01",{"BKG-02"}),[])
    def test_db_test_and_bad_text(self):
        self.assertEqual(references("supabase/tests/booking.sql",b"-- BKG-02",{"BKG-02"})[0]["scenario"],"BKG-02")
        with self.assertRaises(TraceabilityBlocked):references("tests/e2e/booking.spec.ts",b"\xff",{"BKG-02"})
