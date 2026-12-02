import hashlib
import json
from pathlib import Path
import subprocess
import tempfile
import unittest

from acquisition.inventory import Approval, InventoryError, inventory
from planning import discover_scope, plan_from_git
from policy.plan import PlanBlocked


class PlanningTest(unittest.TestCase):
    def setUp(self):
        workspace = tempfile.TemporaryDirectory()
        self.addCleanup(workspace.cleanup)
        self.repository = Path(workspace.name)
        self.git("init", "--quiet", "--object-format=sha1")
        self.write("package.json", '{"name":"root"}')
        self.write("apps/frontend/package.json", '{"dependencies":{"next":"15.0.0","react":"19.0.0"}}')
        self.write("apps/frontend/src/app/items/route.ts", "// recorded route marker")
        self.write("services/workers/pyproject.toml", '[project]\nname="workers"\ndependencies=["FastAPI>=0.1", "psycopg[binary]"]')
        self.write("services/workers/Dockerfile", "# recorded container marker")
        self.approved_scope = {
            ".": ["node"],
            "apps/frontend": ["node", "web", "api"],
            "services/workers": ["python", "api", "database", "container"],
        }
        caps = {item for group in self.approved_scope.values() for item in group}
        definition = {"mode": "manual", "critical": True, "required_evidence": ["review"]}
        self.policy = json.dumps({
            "version": "1", "profile": "research",
            "checks": {name: definition for name in caps | {"baseline"}},
            "tiers": {"default": {"baseline": ["baseline"],
                                   "capabilities": {name: [name] for name in caps}}},
        }, sort_keys=True).encode()

    def git(self, *args):
        return subprocess.check_output(["git", "-C", self.repository, *args], text=True).strip()

    def write(self, path, text):
        target = self.repository / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding="utf-8")

    def commit(self):
        self.git("add", ".")
        self.git("-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid",
                 "commit", "--quiet", "-m", "fixture")
        return {
            "repository": "example/mixed",
            "commit": self.git("rev-parse", "HEAD"),
            "tree": self.git("rev-parse", "HEAD^{tree}"),
        }

    def approve(self, target):
        return {**target, "approval_ref": "approval-1", "scope": self.approved_scope,
                "policy_sha256": hashlib.sha256(self.policy).hexdigest(),
                "profile": "research", "risk_tier": "default"}

    def discover(self, target):
        return discover_scope(inventory(self.repository / ".git", Approval(**target)))

    def draft(self, target):
        return plan_from_git(self.repository / ".git", self.policy, self.approve(target))

    def test_exact_nested_component_scope_drives_plan(self):
        target = self.commit()
        self.write("apps/frontend/package.json", '{"dependencies":{"express":"1"}}')
        compiled = self.draft(target)
        result = json.loads(compiled.payload)
        self.assertEqual(result["scope"], {key: sorted(items) for key, items in self.approved_scope.items()})
        self.assertEqual(result["target"], target)
        self.assertEqual(result["inventory_sha256"], self.discover(target).inventory_sha256)
        self.assertEqual(result["discovery_version"], 1)
        self.assertEqual(compiled, self.draft(target))
        self.assertIn("services/workers:container", {check["plan_check_id"] for check in result["checks"]})
        self.assertFalse(result["execution_authorized"])
        self.assertFalse(result["release_authorized"])

    def test_path_marker_is_attributed_to_nearest_component_and_route_root(self):
        self.write("apps/frontend/examples/app/not-a-route/route.ts", "// outside route root")
        (self.repository / "apps/frontend/src/app/items/route.ts").unlink()
        report = self.discover(self.commit())
        self.assertTrue(report.complete)
        self.assertEqual(report.scope["apps/frontend"], ["node", "web"])
        self.assertEqual(report.scope["."], ["node"])

    def test_missing_approved_capability_blocks_plan(self):
        target = self.commit()
        self.approved_scope["services/workers"].remove("database")
        with self.assertRaisesRegex(PlanBlocked, "SCOPE_MISMATCH"):
            self.draft(target)

    def test_unsupported_ecosystem_blocks_entire_draft(self):
        self.write("tools/service/go.mod", "module example.com/service")
        target = self.commit()
        report = self.discover(target)
        self.assertFalse(report.complete)
        self.assertIn("UNSUPPORTED_ECOSYSTEM", {item["code"] for item in report.blockers})
        with self.assertRaisesRegex(PlanBlocked, "INCOMPLETE_SCOPE"):
            self.draft(target)

    def test_workspace_markers_block_incomplete_scope(self):
        self.write("package.json", '{"name":"root","workspaces":["apps/*"]}')
        self.write("ops/pnpm-workspace.yaml", "packages:\n  - apps/*\n")
        report = self.discover(self.commit())
        self.assertFalse(report.complete)
        self.assertIn("UNRESOLVED_WORKSPACE", {item["code"] for item in report.blockers})

    def test_dynamic_python_dependencies_block(self):
        self.write("services/workers/pyproject.toml", '[project]\nname="workers"\ndynamic=["dependencies"]')
        target = self.commit()
        self.assertIn("UNRESOLVED_PYTHON_DEPENDENCIES", {item["code"] for item in self.discover(target).blockers})
        with self.assertRaisesRegex(PlanBlocked, "INCOMPLETE_SCOPE"):
            self.draft(target)

    def test_invalid_python_manifest_fails_closed(self):
        self.write("services/workers/pyproject.toml", "[project\ndependencies = []")
        with self.assertRaisesRegex(InventoryError, "INVALID_PYTHON_MANIFEST"):
            self.draft(self.commit())

    def test_unowned_application_evidence_blocks(self):
        (self.repository / "package.json").unlink()
        self.write("ops/Dockerfile", "# isolated config marker")
        report = self.discover(self.commit())
        self.assertIn({"code": "UNOWNED_SURFACE", "path": "ops/Dockerfile"}, report.blockers)

    def test_sql_config_and_non_postgresql_markers(self):
        self.write("supabase/config.toml", "# observed config")
        self.write("supabase/migrations/01.sql", "select 1;")
        self.write("services/workers/pyproject.toml", '[project]\nname="workers"\ndependencies=["pymongo"]')
        report = self.discover(self.commit())
        self.assertEqual(report.scope["."], ["database", "node", "supabase"])
        self.assertIn("UNSUPPORTED_DATASTORE", {item["code"] for item in report.blockers})

    def test_discovery_keeps_ecosystem_namespaces_separate(self):
        self.write("package.json", '{"dependencies":{"flask":"1"}}')
        self.write("services/workers/pyproject.toml", '[project]\nname="workers"\ndependencies=["next"]')
        self.write("services/workers/app/example/route.ts", "// independent path")
        report = self.discover(self.commit())
        self.assertEqual(report.scope["."], ["node"])
        self.assertEqual(report.scope["services/workers"], ["container", "python"])

    def test_unsupported_mobile_marker_prevents_plan(self):
        self.write("package.json", '{"dependencies":{"react-native":"1"}}')
        target = self.commit()
        self.assertIn("UNSUPPORTED_ECOSYSTEM", {item["code"] for item in self.discover(target).blockers})
        with self.assertRaisesRegex(PlanBlocked, "INCOMPLETE_SCOPE"):
            self.draft(target)


if __name__ == "__main__":
    unittest.main()
