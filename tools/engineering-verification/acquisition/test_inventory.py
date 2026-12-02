import hashlib
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

from inventory import Approval, InventoryError, inventory


class InventoryTests(unittest.TestCase):
    def setUp(self):
        workspace = tempfile.TemporaryDirectory()
        self.addCleanup(workspace.cleanup)
        self.repo = Path(workspace.name)
        self.git("init", "--quiet", "--object-format=sha1")
        self.package = b'{"name":"web"}\n'
        self.write("apps/web/package.json", self.package)
        self.write("apps/web/package-lock.json", b'{"lockfileVersion":3}\n')
        self.write("services/api/pyproject.toml", b'[project]\nname="api"\n')
        self.write("services/api/server.py", b'raise RuntimeError("must never run")\n')
        self.commit = self.save()
        self.tree = self.git("rev-parse", "HEAD^{tree}")

    def write(self, name, data):
        path = self.repo / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)

    def git(self, *args):
        return subprocess.check_output(["git", "-C", self.repo, *args], text=True).strip()

    def save(self):
        self.git("add", ".")
        self.git("-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid",
                 "commit", "-qm", "fixture")
        return self.git("rev-parse", "HEAD")

    def scan(self, commit=None, tree=None):
        return inventory(self.repo / ".git", Approval(
            "example/sample", commit or self.commit, tree or self.tree,
        ))

    def test_inventory_binds_committed_bytes_across_components(self):
        self.write("apps/web/package.json", b'{"name":"uncommitted"}')
        result = self.scan()
        self.assertEqual(result["file_count"], 4)
        self.assertEqual(result["tree"], self.tree)
        self.assertEqual(result["commit"], self.commit)
        self.assertEqual(result["repository"], "example/sample")
        self.assertEqual(result["components"], ["apps/web", "services/api"])
        package = result["manifests"]["apps/web/package.json"]
        self.assertEqual(package["sha256"], hashlib.sha256(self.package).hexdigest())
        self.assertEqual(package["blob"], self.git("rev-parse", "HEAD:apps/web/package.json"))
        self.assertIn("apps/web/package-lock.json", result["manifests"])
        self.assertEqual(result, self.scan())

    def test_wrong_tree_blocks(self):
        with self.assertRaisesRegex(InventoryError, "TREE_MISMATCH"):
            self.scan(tree="1" * 40)

    def test_ref_is_not_an_approval(self):
        with self.assertRaisesRegex(InventoryError, "INVALID_APPROVAL"):
            self.scan(commit="HEAD")

    def test_wrong_object_type_blocks(self):
        with self.assertRaisesRegex(InventoryError, "OBJECT_UNAVAILABLE"):
            self.scan(commit=self.tree)

    def test_symlink_blocks_entire_inventory(self):
        os.symlink("server.py", self.repo / "services/api/link")
        commit = self.save()
        with self.assertRaisesRegex(InventoryError, "UNSUPPORTED_TREE_ENTRY"):
            self.scan(commit, self.git("rev-parse", "HEAD^{tree}"))

    def test_unavailable_manifest_blocks_instead_of_returning_partial_inventory(self):
        blob = self.git("rev-parse", "HEAD:apps/web/package.json")
        (self.repo / ".git/objects" / blob[:2] / blob[2:]).unlink()
        with self.assertRaisesRegex(InventoryError, "OBJECT_UNAVAILABLE"):
            self.scan()

    def test_oversize_manifest_blocks(self):
        self.write("apps/web/package.json", b" " * (2 * 1024 * 1024 + 1))
        commit = self.save()
        with self.assertRaisesRegex(InventoryError, "OBJECT_LIMIT"):
            self.scan(commit, self.git("rev-parse", "HEAD^{tree}"))

    def test_replacement_refs_do_not_change_approved_commit(self):
        self.write("unapproved.txt", b"extra")
        replacement = self.save()
        self.git("replace", self.commit, replacement)
        self.assertEqual(self.scan()["file_count"], 4)


if __name__ == "__main__":
    unittest.main()
