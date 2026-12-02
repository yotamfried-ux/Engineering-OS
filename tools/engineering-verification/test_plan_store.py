from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
import sqlite3
import tempfile
import unittest

from plan_store import PlanStore, PlanStoreBlocked
from policy.plan import CompiledPlan


def draft(ref):
    payload = json.dumps({"decision": "NO_GO", "approval_ref": ref,
                          "approval_issuer": "owner-1", "approval_sha256": "a" * 64,
                          "execution_authorized": False, "release_authorized": False},
                         sort_keys=True, separators=(",", ":")).encode()
    return CompiledPlan(payload, hashlib.sha256(payload).hexdigest())


class PlanStoreTest(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name) / "plans.sqlite3"
        self.store = PlanStore(self.path)

    def test_restart_and_identical_retry(self):
        plan = draft("original")
        self.assertEqual(self.store._record("team", "request-1", plan), plan)
        reopened = PlanStore(self.path)
        self.assertEqual(reopened.get("team", "request-1"), plan)
        self.assertEqual(reopened._record("team", "request-1", plan), plan)

    def test_conflicting_retry_preserves_original(self):
        self.store._record("team", "request", draft("original"))
        with self.assertRaisesRegex(PlanStoreBlocked, "IDEMPOTENCY_CONFLICT"):
            self.store._record("team", "request", draft("replacement"))
        self.assertEqual(self.store.get("team", "request"), draft("original"))

    def test_request_keys_are_tenant_scoped(self):
        self.store._record("team-a", "request", draft("first"))
        self.assertIsNone(self.store.get("team-b", "request"))
        self.store._record("team-b", "request", draft("second"))
        self.assertEqual(self.store.get("team-a", "request"), draft("first"))
        self.assertEqual(self.store.get("team-b", "request"), draft("second"))

    def test_concurrent_conflicts_select_one_winner(self):
        plans = [draft("first"), draft("second")] * 4

        def submit(plan):
            try:
                return self.store._record("team", "request", plan)
            except PlanStoreBlocked as exc:
                self.assertEqual(str(exc), "IDEMPOTENCY_CONFLICT")
                return None

        with ThreadPoolExecutor(max_workers=8) as executor:
            results = list(executor.map(submit, plans))
        winner = self.store.get("team", "request")
        self.assertIn(winner, plans)
        self.assertEqual(results.count(winner), 4)
        self.assertEqual(results.count(None), 4)

    def test_mismatched_payload_digest_and_unsafe_plans_block(self):
        wrong = CompiledPlan(draft("wrong").payload, "0" * 64)
        unsafe = b'{"decision":"NO_GO","execution_authorized":true}'
        missing_proof = b'{"decision":"NO_GO","execution_authorized":false,"release_authorized":false}'
        for plan in (wrong, CompiledPlan(unsafe, hashlib.sha256(unsafe).hexdigest()),
                     CompiledPlan(missing_proof, hashlib.sha256(missing_proof).hexdigest())):
            with self.assertRaisesRegex(PlanStoreBlocked, "INVALID_PLAN"):
                self.store._record("team", "request", plan)
        self.assertIsNone(self.store.get("team", "request"))

    def test_corrupted_stored_bytes_fail_closed(self):
        self.store._record("team", "request", draft("original"))
        with sqlite3.connect(self.path) as connection:
            connection.execute("UPDATE plans SET payload = ?", (draft("replacement").payload,))
        with self.assertRaisesRegex(PlanStoreBlocked, "STORED_PLAN_INVALID"):
            self.store.get("team", "request")
        with self.assertRaisesRegex(PlanStoreBlocked, "STORED_PLAN_INVALID"):
            self.store._record("team", "request", draft("original"))

    def test_invalid_keys_fail_closed(self):
        with self.assertRaisesRegex(PlanStoreBlocked, "INVALID_REQUEST_IDENTITY"):
            self.store.get("team/other", "request")

    def test_missing_database_path_fails_closed(self):
        with self.assertRaisesRegex(PlanStoreBlocked, "PLAN_STORE_UNAVAILABLE"):
            PlanStore(self.path / "not-a-directory")


if __name__ == "__main__":
    unittest.main()
