import copy,json,unittest
from pathlib import Path
from pilot_plan import compile_plan,PlanBlocked
ROOT=Path(__file__).parent
class ToriPlanTest(unittest.TestCase):
    def setUp(self):self.inventory=json.loads((ROOT/"source-inventory.json").read_text())
    def test_frozen_real_inventory(self):
        p=compile_plan(self.inventory)
        self.assertEqual(p["target"]["commit"],"57f30cb64411bb5c473c5973d1d19871743cd49b")
        self.assertEqual(p["counts"],{"scenarios":144,"required":143,"critical":63,"layer_obligations":196,"excluded_review":1})
        self.assertEqual(len(p["obligations"]),196)
        self.assertEqual(len({x["id"] for x in p["obligations"]}),196)
        self.assertTrue(all(x["target_status"]=="NOT_TESTED" for x in p["obligations"]))
        self.assertEqual(p["excluded_review"],["BIL-12"])
        self.assertEqual(p["decision"],"NO_GO")
        self.assertFalse(p["execution_authorized"])
        self.assertFalse(p["release_authorized"])
    def test_all_layers_and_critical_requirements_mapped(self):
        p=compile_plan(self.inventory)
        self.assertEqual({x["layer"] for x in p["obligations"]},set("UDICESFXAR"))
        self.assertTrue(all(x["required_tools"] for x in p["obligations"]))
        self.assertEqual({x["scenario"] for x in p["obligations"] if x["priority"]=="P0"},{x["id"] for x in self.inventory["scenarios"] if x["priority"]=="P0"})
        self.assertEqual({x["scenario"] for x in p["obligations"] if x["layer"]=="R"},{"CAT-07","BKG-18","NTF-07","BIL-10","BIL-11","OPS-07","OPS-08","OPS-09"})
        self.assertTrue(all(x["target_status"]=="NOT_TESTED" and x["resolution"]=="SCOPE_OR_LAYER_REVIEW_REQUIRED" for x in p["obligations"] if x["layer"]=="R"))
        self.assertIn("pgTAP",next(x for x in p["obligations"] if x["layer"]=="D")["required_tools"])
        self.assertIn("Playwright",next(x for x in p["obligations"] if x["layer"]=="E")["required_tools"])
    def test_drift_and_unsafe_claims_fail_closed(self):
        changes=[("missing scenario",lambda x:x["scenarios"].pop()),("duplicate",lambda x:x["scenarios"].__setitem__(1,x["scenarios"][0])),("unsupported layer",lambda x:x["scenarios"][0]["layers"].append("Y")),("changed revision",lambda x:x.update(commit="f"*40)),("external authority",lambda x:x.update(execution_authorized=True)),("production",lambda x:x["source_observations"].update(production_credentials_permitted=True)),("downgrade",lambda x:x["scenarios"][0].update(priority="P2")),("relabel",lambda x:x["scenarios"][0].update(id="OTHER-99")),("changed lock",lambda x:x["sources"].update({"package-lock.json":"f"*40})),("caller status",lambda x:x["scenarios"][0].update(target_status="PASS"))]
        for name,change in changes:
            with self.subTest(name=name):
                q=copy.deepcopy(self.inventory);change(q)
                with self.assertRaises(PlanBlocked):compile_plan(q)
    def test_no_implicit_approval_and_deterministic(self):
        p=compile_plan(self.inventory)
        self.assertEqual(p,compile_plan(copy.deepcopy(self.inventory)))
        self.assertEqual(p["readiness"],"BLOCKED")
        self.assertTrue({"runner","private_n8n_transport","signed_scope","source_tree","independent_evidence","approved_oracle","cleanup"}<=set(p["blockers"]))
        self.assertNotIn("command",json.dumps(p["obligations"]))
if __name__=="__main__":unittest.main()
