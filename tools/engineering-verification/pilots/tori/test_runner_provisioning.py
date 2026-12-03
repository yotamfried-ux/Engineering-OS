import unittest

from runner_provisioning import CATEGORY, SERVICE, WORKFLOWS, assess


class RunnerProvisioningTest(unittest.TestCase):
    def setUp(self):
        self.snapshot = {
            "service_registry": {"operation_id": "op-1", "services": ["n8n", "maintenance"], "deployable": ["maintenance"]},
            "capability_registry": {"operation_id": "op-2", "tools": 134, "registration_tools": []},
            "authorization": {"category": CATEGORY, "resource": SERVICE, "scope": "service:register",
                              "missing_scopes": ["service:register"], "has_active_grant": False,
                              "auto_grant_eligible": False, "policy_reason": "OWNER_APPROVAL_REQUIRED_FOR_CATEGORY"},
            "workflows": [{"id": name, "active": False} for name in sorted(WORKFLOWS)],
            "pending_approvals": 0,
        }

    def test_missing_runner_requires_real_registration_and_owner_action(self):
        result = assess(self.snapshot)
        self.assertIn("NO_MAINTENANCE_REGISTRATION_OPERATION", result["blockers"])
        self.assertIn("OWNER_REGISTRATION_AUTHORIZATION_REQUIRED", result["blockers"])
        self.assertEqual(result["status"], "BLOCKED")

    def test_registered_service_still_requires_execution_qualification(self):
        self.snapshot["service_registry"]["services"].append(SERVICE)
        self.snapshot["service_registry"]["deployable"].append(SERVICE)
        result = assess(self.snapshot)
        self.assertEqual(result["status"], "REGISTRY_PRESENT_QUALIFICATION_REQUIRED")
        self.assertEqual(result["decision"], "NO_GO")
        self.assertFalse(result["target_execution_authorized"])
        self.assertFalse(result["release_authorized"])

    def test_partial_or_unmatched_workflow_inventory_is_rejected(self):
        self.snapshot["workflows"].pop()
        with self.assertRaises(ValueError):
            assess(self.snapshot)

    def test_active_draft_is_visible(self):
        self.snapshot["workflows"][0]["active"] = True
        self.assertIn("RESEARCH_WORKFLOW_ACTIVE", assess(self.snapshot)["blockers"])

    def test_deployability_without_registration_is_inconsistent(self):
        self.snapshot["service_registry"]["deployable"].append(SERVICE)
        with self.assertRaises(ValueError):
            assess(self.snapshot)
