import hashlib
import json
import unittest

from plan import PlanBlocked, compile_plan

COMMIT = "1" * 40
TREE = "2" * 40


class PlanTests(unittest.TestCase):
    def setUp(self):
        self.policy = {
            "version": "research-01",
            "profile": "web-research",
            "checks": {
                "typecheck": {
                    "mode": "native", "adapter": "typecheck-v1",
                    "adapter_sha256": "a" * 64, "required_evidence": ["exit", "report"],
                    "critical": True,
                },
                "policy-review": {
                    "mode": "manual", "required_evidence": ["decision"], "critical": True,
                },
                "contract": {
                    "mode": "native", "adapter": "contract-v1",
                    "adapter_sha256": "b" * 64, "required_evidence": ["report", "exit"],
                    "critical": True,
                },
                "platform-review": {
                    "mode": "external", "required_evidence": ["review-reference"],
                    "critical": False,
                },
            },
            "tiers": {
                "high": {
                    "baseline": ["typecheck", "policy-review"],
                    "capabilities": {"web": ["platform-review"], "api": ["contract"]},
                },
            },
        }
        self.identity = {"repository": "example/repo", "commit": COMMIT, "tree": TREE}
        self.scope = {"apps/site": ["web", "api"], "apps/admin": ["web"]}
        self.approval = {
            "approval_ref": "scope-01", **self.identity,
            "policy_sha256": self.policy_digest(),
            "profile": "web-research", "risk_tier": "high",
            "scope": self.scope,
        }
        self.observed = {**self.identity, "complete": True, "scope": self.scope.copy()}

    def policy_bytes(self):
        return json.dumps(self.policy, sort_keys=True, separators=(",", ":")).encode()

    def policy_digest(self):
        return hashlib.sha256(self.policy_bytes()).hexdigest()

    def compile(self):
        return compile_plan(self.policy_bytes(), self.approval, self.observed)

    def test_binds_exact_policy_identity_components_and_evidence_requirements(self):
        compiled = self.compile()
        result = json.loads(compiled.payload)
        self.assertEqual(compiled.sha256, hashlib.sha256(compiled.payload).hexdigest())
        self.assertEqual(result["policy_sha256"], self.approval["policy_sha256"])
        self.assertEqual(result["target"], self.identity)
        self.assertEqual(result["approval_ref"], "scope-01")
        self.assertEqual(result["decision"], "NO_GO")
        self.assertFalse(result["execution_authorized"])
        self.assertFalse(result["release_authorized"])
        checks = {(row["component"], row["check_id"]): row for row in result["checks"]}
        self.assertEqual(set(checks), {
            ("apps/admin", "platform-review"), ("apps/admin", "policy-review"),
            ("apps/admin", "typecheck"), ("apps/site", "contract"),
            ("apps/site", "platform-review"), ("apps/site", "policy-review"),
            ("apps/site", "typecheck"),
        })
        self.assertEqual(checks["apps/site", "contract"]["required_evidence"], ["exit", "report"])
        self.assertEqual(checks["apps/site", "contract"]["adapter_sha256"], "b" * 64)
        self.assertEqual(checks["apps/site", "contract"]["status"], "NOT_TESTED")
        self.assertEqual(checks["apps/site", "contract"]["plan_check_id"], "apps/site:contract")
        self.assertEqual(len({row["plan_check_id"] for row in result["checks"]}), len(checks))
        self.assertNotIn("adapter", checks["apps/admin", "platform-review"])
        self.assertEqual(checks["apps/admin", "policy-review"]["mode"], "manual")

    def test_scope_order_does_not_change_plan(self):
        first = self.compile()
        self.approval["scope"] = {"apps/site": ["api", "web"], "apps/admin": ["web"]}
        self.observed["scope"] = {"apps/admin": ["web"], "apps/site": ["api", "web"]}
        self.assertEqual(first, self.compile())

    def test_changed_policy_cannot_use_old_approval(self):
        first = self.compile()
        self.policy["version"] = "research-02"
        with self.assertRaisesRegex(PlanBlocked, "POLICY_MISMATCH"):
            self.compile()
        self.approval["policy_sha256"] = self.policy_digest()
        self.assertNotEqual(first.sha256, self.compile().sha256)

    def test_incomplete_inventory_and_wrong_identity_block(self):
        self.observed["complete"] = False
        with self.assertRaisesRegex(PlanBlocked, "INCOMPLETE_SCOPE"):
            self.compile()
        self.observed["complete"] = True
        self.observed["tree"] = "3" * 40
        with self.assertRaisesRegex(PlanBlocked, "TARGET_MISMATCH"):
            self.compile()

    def test_undeclared_or_missing_component_blocks(self):
        self.observed["scope"]["apps/extra"] = ["web"]
        with self.assertRaisesRegex(PlanBlocked, "SCOPE_MISMATCH"):
            self.compile()
        del self.observed["scope"]["apps/extra"]
        del self.observed["scope"]["apps/admin"]
        with self.assertRaisesRegex(PlanBlocked, "SCOPE_MISMATCH"):
            self.compile()

    def test_unknown_and_duplicate_scope_block(self):
        for names in (["mobile"], ["web", "web"]):
            with self.subTest(names=names):
                self.approval["scope"] = {"apps/site": names}
                self.observed["scope"] = {"apps/site": names}
                with self.assertRaisesRegex(PlanBlocked, "INVALID_SCOPE"):
                    self.compile()

    def test_inventory_cannot_override_policy_or_authorize_release(self):
        self.observed["policy"] = self.policy
        self.observed["release_authorized"] = True
        with self.assertRaisesRegex(PlanBlocked, "INVALID_OBSERVATION"):
            self.compile()

    def test_unrecognized_check_and_duplicate_policy_keys_fail_closed(self):
        self.policy["tiers"]["high"]["baseline"] = ["not-in-catalog"]
        self.approval["policy_sha256"] = self.policy_digest()
        with self.assertRaisesRegex(PlanBlocked, "INVALID_POLICY"):
            self.compile()
        bad = b'{"version":"old","version":"new"}'
        self.approval["policy_sha256"] = hashlib.sha256(bad).hexdigest()
        with self.assertRaisesRegex(PlanBlocked, "INVALID_POLICY"):
            compile_plan(bad, self.approval, self.observed)

    def test_invalid_policy_numbers_or_encoding_are_reported_as_blocked(self):
        for bad in (b'{"version":' + b"1" * 8192 + b"}", b"\xff"):
            with self.subTest(length=len(bad)):
                self.approval["policy_sha256"] = hashlib.sha256(bad).hexdigest()
                with self.assertRaisesRegex(PlanBlocked, "INVALID_POLICY"):
                    compile_plan(bad, self.approval, self.observed)

    def test_unsupported_tier_or_ambiguous_component_blocks(self):
        self.approval["risk_tier"] = "unapproved-tier"
        with self.assertRaisesRegex(PlanBlocked, "UNSUPPORTED_PROFILE"):
            self.compile()
        self.approval["risk_tier"] = "high"
        self.approval["scope"] = self.observed["scope"] = {"apps/../site": ["web"]}
        with self.assertRaisesRegex(PlanBlocked, "INVALID_SCOPE"):
            self.compile()
