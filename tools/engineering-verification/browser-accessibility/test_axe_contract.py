import unittest
from axe_contract import classify, RULES

def row(name, impact=None):
    return {"id":name,"impact":impact,"nodes":[{"target":["#fixture"]}]}

def sample():
    return {"testEngine":{"name":"axe-core","version":"4.11.1"},
            "passes":[row(x) for x in RULES],"violations":[],"incomplete":[],"inapplicable":[]}

class AxeContractTests(unittest.TestCase):
    def check(self, data, expected):
        actual=classify(data)
        self.assertEqual(actual["status"],expected)
        self.assertIs(actual["release_authorized"],False)
        return actual
    def test_clean(self):
        self.check(sample(),"PASS")
    def test_violation(self):
        s=sample();s["passes"].pop(0);s["violations"]=[row(RULES[0],"critical")]
        self.assertEqual(self.check(s,"FAIL")["violations"],[{"id":RULES[0],"impact":"critical","nodes":1}])
    def test_incomplete(self):
        s=sample();s["passes"].pop(0);s["incomplete"]=[row(RULES[0])]
        self.check(s,"BLOCKED")
    def test_missing_rule(self):
        s=sample();s["passes"].pop();self.check(s,"BLOCKED")
    def test_duplicate(self):
        s=sample();s["violations"]=[row(RULES[0],"serious")];self.check(s,"ERROR")
    def test_inapplicable(self):
        s=sample();s["passes"].pop(0);s["inapplicable"]=[row(RULES[0])]
        self.check(s,"BLOCKED")
    def test_unknown_rule(self):
        s=sample();s["passes"].append(row("unexpected"));self.check(s,"ERROR")
    def test_wrong_engine(self):
        s=sample();s["testEngine"]["version"]="0";self.check(s,"ERROR")
    def test_empty_nodes(self):
        s=sample();s["passes"][0]["nodes"]=[];self.check(s,"ERROR")
    def test_invalid_impact(self):
        s=sample();s["passes"].pop(0);s["violations"]=[row(RULES[0],"unknown")];self.check(s,"ERROR")
    def test_malformed(self):
        for s in (None,{},{"passes":None}):
            self.check(s,"ERROR")
    def test_failure_and_incomplete_not_green(self):
        s=sample();s["passes"]=s["passes"][2:];s["violations"]=[row(RULES[0],"serious")];s["incomplete"]=[row(RULES[1])]
        self.check(s,"FAIL")
if __name__=="__main__":unittest.main()
