import base64
import hashlib
import http.client
import json
from threading import Thread
import unittest
from wsgiref.simple_server import WSGIRequestHandler, make_server

from plan_store import PlanStore
from research_api import Tenant, research_api
import test_scope_approval as fixtures


class QuietHandler(WSGIRequestHandler):
    def log_message(self, format, *args):
        pass


class ResearchAPITest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        fixtures.ScopeApprovalTest.setUpClass()
        cls.addClassCleanup(fixtures.ScopeApprovalTest.doClassCleanups)

    def setUp(self):
        fixture = fixtures.ScopeApprovalTest()
        self.addCleanup(fixture.doCleanups)
        fixture.setUp()
        self.fixture = fixture
        self.token_a = "a" * 32
        self.token_b = "b" * 32
        self.tenants = {}
        for name, token in (("team-a", self.token_a), ("team-b", self.token_b)):
            self.tenants[hashlib.sha256(token.encode()).hexdigest()] = Tenant(
                name, fixture.mirrors, fixture.policy, fixture.keyring, frozenset(),
            )
        store = PlanStore(fixture.repo / "api.sqlite3")
        self.app = research_api(store, self.tenants, clock=lambda: 2000)
        self.server = make_server("127.0.0.1", 0, self.app, handler_class=QuietHandler)
        self.addCleanup(self.server.server_close)
        worker = Thread(target=self.server.serve_forever, kwargs={"poll_interval": 0.01})
        worker.start()
        self.addCleanup(worker.join, 2)
        self.addCleanup(self.server.shutdown)

    def wire(self):
        approval = self.fixture.payload()
        signature = self.fixture.sign(approval)
        return {"approval": base64.b64encode(approval).decode(),
                "signature": base64.b64encode(signature).decode()}

    def call(self, method, path, token=None, body=None, headers=None):
        wire_headers = {} if headers is None else dict(headers)
        if token is not None:
            wire_headers["Authorization"] = "Bearer " + token
        if isinstance(body, dict):
            body = json.dumps(body).encode()
            wire_headers["Content-Type"] = "application/json"
        connection = http.client.HTTPConnection("127.0.0.1", self.server.server_port, timeout=3)
        try:
            connection.request(method, path, body=body, headers=wire_headers)
            response = connection.getresponse()
            self.assertEqual(response.getheader("Cache-Control"), "no-store")
            return response.status, json.loads(response.read())
        finally:
            connection.close()

    def test_real_http_signed_submission_retry_and_tenant_read(self):
        wire = self.wire()
        self.assertEqual(self.call("GET", "/v1/plans/request-a")[0], 401)
        self.assertEqual(self.call("POST", "/v1/plans/request-a", "z" * 32, wire)[0], 401)
        status, result = self.call("POST", "/v1/plans/request-a", self.token_a, wire)
        self.assertEqual(status, 200)
        self.assertEqual(result["plan"]["decision"], "NO_GO")
        self.assertFalse(result["plan"]["execution_authorized"])
        self.assertFalse(result["plan"]["release_authorized"])
        self.assertEqual(self.call("POST", "/v1/plans/request-a", self.token_a, wire), (200, result))
        self.assertEqual(self.call("GET", "/v1/plans/request-a", self.token_a), (200, result))
        self.assertEqual(self.call("GET", "/v1/plans/request-a", self.token_b)[0], 404)

    def test_changed_signed_plan_keeps_original(self):
        status, original = self.call("POST", "/v1/plans/request-a", self.token_a, self.wire())
        self.assertEqual(status, 200)
        self.fixture.approval["approval_ref"] = "another-scope"
        status, conflict = self.call("POST", "/v1/plans/request-a", self.token_a, self.wire())
        self.assertEqual((status, conflict), (409, {"error": "IDEMPOTENCY_CONFLICT"}))
        self.assertEqual(self.call("GET", "/v1/plans/request-a", self.token_a), (200, original))

    def test_payload_cannot_select_identity_policy_or_mirror(self):
        for field in ("tenant", "policy", "mirror", "command"):
            with self.subTest(field=field):
                wire = self.wire()
                wire[field] = "other"
                self.assertEqual(self.call("POST", "/v1/plans/request-a", self.token_a, wire),
                                 (400, {"error": "INVALID_REQUEST"}))

    def test_signed_scope_rejection_and_invalid_input(self):
        bad_signature = self.wire()
        bad_signature["signature"] = base64.b64encode(bytes(64)).decode()
        self.assertEqual(self.call("POST", "/v1/plans/request-a", self.token_a, bad_signature),
                         (403, {"error": "INVALID_SIGNATURE"}))
        wrong_encoding = self.wire()
        wrong_encoding["approval"] = "***"
        self.assertEqual(self.call("POST", "/v1/plans/request-a", self.token_a, wrong_encoding)[0], 400)
        duplicate = b'{"approval":"a","approval":"a","signature":"b"}'
        self.assertEqual(self.call("POST", "/v1/plans/request-a", self.token_a, duplicate,
                                   {"Content-Type": "application/json"})[0], 400)
        self.assertEqual(self.call("POST", "/v1/plans/request-a", self.token_a,
                                   b"x" * 180001, {"Content-Type": "application/json"})[0], 413)

    def test_media_route_and_method_rejections(self):
        self.assertEqual(self.call("POST", "/v1/plans/request-a", self.token_a, b"{}")[0], 415)
        self.assertEqual(self.call("DELETE", "/v1/plans/request-a", self.token_a)[0], 405)
        self.assertEqual(self.call("GET", "/v1/plans/a/b", self.token_a)[0], 404)
        self.assertEqual(self.call("GET", "/v1/plans/request-a?tenant=team-b", self.token_a)[0], 400)


if __name__ == "__main__":
    unittest.main()
