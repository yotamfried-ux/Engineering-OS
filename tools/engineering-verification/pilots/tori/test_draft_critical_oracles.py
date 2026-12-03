import copy
import json
import unittest
from pathlib import Path

from pilot_plan import PlanBlocked, compile_plan


ROOT = Path(__file__).parent


class ToriDraftCriticalOraclesTest(unittest.TestCase):
    def setUp(self):
        self.draft = json.loads((ROOT / "draft-critical-oracles.json").read_text())
        self.inventory = json.loads((ROOT / "source-inventory.json").read_text())
        self.source_proof = json.loads((ROOT / "source-proof.json").read_text())
        self.traceability = json.loads((ROOT / "traceability-summary.json").read_text())
        self.plan = compile_plan(self.inventory)
        self.rows = {row["scenario_id"]: row for row in self.draft["scenarios"]}

    def test_selection_preserves_exact_sets_and_single_overlap(self):
        unlayered = {
            item["scenario"] for item in self.plan["obligations"] if item["layer"] == "R"
        }
        critical_unreferenced = set(self.traceability["critical_without_reference"])
        self.assertEqual(len(unlayered), 8)
        self.assertEqual(len(critical_unreferenced), 18)
        self.assertEqual(unlayered & critical_unreferenced, {"OPS-07"})
        self.assertEqual(self.plan["excluded_review"], ["BIL-12"])
        self.assertEqual(set(self.rows), unlayered | critical_unreferenced | {"BIL-12"})
        self.assertEqual(len(self.draft["scenarios"]), len(self.rows))
        self.assertEqual(
            self.draft["draft_selection_counts"],
            {
                "critical_without_lexical_reference": 18,
                "unlayered_required": 8,
                "overlap_scenarios": ["OPS-07"],
                "distinct_required": 25,
                "proposed_exclusions": 1,
                "total_distinct": 26,
            },
        )
        for key, row in self.rows.items():
            with self.subTest(scenario=key):
                self.assertIs(row["critical_without_lexical_reference"], key in critical_unreferenced)
                self.assertIs(row["unlayered_required"], key in unlayered)

    def test_source_counts_and_original_plan_layers_remain_authoritative(self):
        for key in ("repository", "commit"):
            self.assertEqual(self.draft["target"][key], self.plan["target"][key])
        self.assertEqual(self.draft["target"], self.source_proof["target"])
        self.assertEqual(self.draft["target"], self.traceability["target"])
        self.assertEqual(
            self.draft["catalog_counts"],
            {
                "scenarios": 144,
                "required": 143,
                "critical": 63,
                "explicit_layer_obligations": 188,
                "unlayered_required_obligations": 8,
                "total_obligations": 196,
                "required_with_lexical_reference": 91,
                "critical_with_lexical_reference": 45,
                "critical_without_lexical_reference": 18,
            },
        )
        obligations = self.plan["obligations"]
        self.assertEqual(len(obligations), 196)
        self.assertEqual(sum(item["layer"] != "R" for item in obligations), 188)
        self.assertTrue(all(item["target_status"] == "NOT_TESTED" for item in obligations))
        for source in self.inventory["scenarios"]:
            key = source["id"]
            if key not in self.rows:
                continue
            with self.subTest(scenario=key):
                row = self.rows[key]
                original = [item for item in obligations if item["scenario"] == key]
                self.assertEqual(row["priority"], source["priority"])
                self.assertEqual(row["catalog_scope"], source["scope"])
                self.assertEqual(row["catalog_layers"], source["layers"])
                self.assertEqual(row["effective_plan_layers"], [item["layer"] for item in original])
                if original:
                    self.assertEqual({row["original_resolution"]}, {item["resolution"] for item in original})

    def test_drafts_are_unverified_and_case_ids_are_unique(self):
        self.assertEqual(self.draft["artifact_status"], "DRAFT_REVIEW_REQUIRED")
        self.assertEqual(self.draft["pilot_decision"], "NO_GO")
        self.assertIsNone(self.draft["approval_ref"])
        for field in ("execution_authorized", "release_authorized", "target_code_executed", "oracle_approved"):
            self.assertIs(self.draft[field], False)

        case_ids = set()
        for key, row in self.rows.items():
            with self.subTest(scenario=key):
                self.assertEqual(row["target_status"], "NOT_TESTED")
                self.assertEqual(row["oracle_review_status"], "DRAFT_REVIEW_REQUIRED")
                self.assertIs(row["assertions_verified"], False)
                for field in ("expected_outcome", "independent_oracle", "limits_and_pending_review"):
                    self.assertTrue(row[field].strip())
                self.assertTrue(row["source_locations"])
                self.assertTrue(row["proposed_cases"])
                if row["catalog_layers"]:
                    self.assertEqual(
                        [case["layer"] for case in row["proposed_cases"]], row["catalog_layers"]
                    )
                for case in row["proposed_cases"]:
                    self.assertRegex(case["case_id"], rf"^TORI-{key}-(?:[UDICESFXA]|MANUAL)$")
                    self.assertEqual(case["case_id"], f"TORI-{key}-{case['layer']}")
                    self.assertNotIn(case["case_id"], case_ids)
                    case_ids.add(case["case_id"])

    def test_bil_12_exclusion_draft_cannot_authorize_or_change_plan(self):
        row = self.rows["BIL-12"]
        self.assertEqual(row["catalog_scope"], "EXCLUDED_FUTURE_REVIEW_REQUIRED")
        self.assertEqual(row["original_resolution"], "EXCLUDED_FUTURE_REVIEW_REQUIRED")
        self.assertEqual(row["effective_plan_layers"], [])
        self.assertEqual(row["scope_exclusion"]["state"], "PROPOSED_EXCLUSION")
        self.assertIs(row["scope_exclusion"]["approved"], False)
        self.assertIsNone(row["scope_exclusion"]["approval_ref"])
        self.assertTrue(all(case["purpose"] == "EXCLUSION_SCOPE_DRAFT" for case in row["proposed_cases"]))
        self.assertTrue(all(item["scenario"] != "BIL-12" for item in self.plan["obligations"]))
        self.assertIs(self.plan["execution_authorized"], False)
        self.assertIs(self.plan["release_authorized"], False)

        for injected_scope in ("REQUIRED", "APPROVED_NOT_APPLICABLE"):
            with self.subTest(scope=injected_scope):
                altered = copy.deepcopy(self.inventory)
                source_row = next(item for item in altered["scenarios"] if item["id"] == "BIL-12")
                source_row["scope"] = injected_scope
                source_row["approval_ref"] = "unverified-draft-claim"
                with self.assertRaisesRegex(PlanBlocked, "^INVENTORY_DRIFT_OR_UNAPPROVED$"):
                    compile_plan(altered)


if __name__ == "__main__":
    unittest.main()
