import base64
import hashlib
import http.client
import json
from pathlib import Path
import selectors
import subprocess
import sys
import tempfile
import time
import unittest

import test_scope_approval as fixtures


_SERVER = Path(__file__).with_name("research_server.py")


class ResearchServerTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        fixtures.ScopeApprovalTest.setUpClass()
        cls.addClassCleanup(fixtures.ScopeApprovalTest.doClassCleanups)

    def setUp(self):
        fixture = fixtures.ScopeApprovalTest()
        self.addCleanup(fixture.doCleanups)
        fixture.setUp()
        self.fixture = fixture
        operator = tempfile.TemporaryDirectory()
        self.addCleanup(operator.cleanup)
        self.operator = Path(operator.name)
        self.config = self.operator / "service.json"
        self.database = self.operator / "plans.sqlite3"
        self.token = "x" * 40
        (self.operator / "policy.json").write_bytes(fixture.policy)
        self.document = {"schema_version":1,"tenants":{"team":{"token_sha256":[
            hashlib.sha256(self.token.encode()).hexdigest()], "policy":"policy.json",
            "issuer_keys":{"owner-1":fixture.keyring["owner-1"].hex()},
            "mirrors":[{"repository":"example/fixture", "issuer":"owner-1",
                        "git_dir":str(fixture.repo / ".git")}],
            "revoked":[]}}}
        self.write_config()

    def write_config(self):
        self.config.write_text(json.dumps(self.document), encoding="utf-8")

    def command(self, *arguments):
        return [sys.executable, "-B", str(_SERVER), "--config", str(self.config),
                "--database", str(self.database), "--port", "0", *arguments]

    def check(self):
        return subprocess.run(self.command("--check"), text=True, capture_output=True, timeout=4)

    def start(self):
        server = subprocess.Popen(self.command(), stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        self.addCleanup(self.stop, server)
        with selectors.DefaultSelector() as selector:
            selector.register(server.stdout, selectors.EVENT_READ)
            self.assertTrue(selector.select(4), "launcher did not report startup")
        ready = json.loads(server.stdout.readline())
        self.assertEqual(ready["host"], "127.0.0.1")
        return server, ready["port"]

    @staticmethod
    def stop(server):
        if server.poll() is None:
            server.terminate()
        try:
            server.communicate(timeout=3)
        except subprocess.TimeoutExpired:
            server.kill()
            server.communicate(timeout=3)

    def http(self, port, method, body=None):
        headers = {"Authorization":f"Bearer {self.token}"}
        if body is not None:
            headers["Content-Type"] = "application/json"
        connection = http.client.HTTPConnection("127.0.0.1", port, timeout=3)
        try:
            connection.request(method, "/v1/plans/restart-check", body=body, headers=headers)
            response = connection.getresponse()
            return response.status, json.loads(response.read())
        finally:
            connection.close()

    def test_dry_run_without_database_or_listener(self):
        result = self.check()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout), {"status":"CONFIG_VALID"})
        self.assertFalse(self.database.exists())

    def test_invalid_token_duplicate_repository_scope_and_policy_escape(self):
        tenant = self.document["tenants"]["team"]
        tenant["token_sha256"].append(tenant["token_sha256"][0])
        self.write_config()
        self.assertEqual(self.check().returncode, 2)
        tenant["token_sha256"].pop()
        tenant["mirrors"].append(tenant["mirrors"][0])
        self.write_config()
        self.assertEqual(self.check().returncode, 2)
        tenant["mirrors"].pop()
        tenant["policy"] = "../policy.json"
        self.write_config()
        self.assertEqual(self.check().returncode, 2)

    def test_unsafe_operator_directory_permissions_block(self):
        self.operator.chmod(0o770)
        self.addCleanup(self.operator.chmod, 0o700)
        result = self.check()
        self.assertEqual(result.returncode, 2)
        self.assertIn("UNPROTECTED_PATH", result.stderr)

    def test_persistent_draft_through_two_clean_child_processes(self):
        now = int(time.time())
        self.fixture.receipt.update(not_before=now - 10, expires_at=now + 60)
        payload = self.fixture.payload()
        signature = self.fixture.sign(payload)
        wire = json.dumps({"approval":base64.b64encode(payload).decode(),
                           "signature":base64.b64encode(signature).decode()})
        first, port = self.start()
        status, original = self.http(port, "POST", wire)
        self.assertEqual(status, 200)
        self.assertEqual(original["plan"]["decision"], "NO_GO")
        self.stop(first)
        self.assertTrue(self.database.is_file())
        self.assertEqual(self.database.stat().st_mode & 0o077, 0)
        _, port = self.start()
        self.assertEqual(self.http(port, "GET"), (200, original))
        self.assertEqual(self.http(port, "POST", wire), (200, original))


if __name__ == "__main__":
    unittest.main()
