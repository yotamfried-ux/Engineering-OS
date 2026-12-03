"""Check lifecycle transitions through independent SQLite connections."""

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
from threading import Barrier
import unittest

from job_cancellation import JobStore


class CancellationStoreTest(unittest.TestCase):
    def setUp(self):
        workspace = TemporaryDirectory()
        self.addCleanup(workspace.cleanup)
        self.path = Path(workspace.name) / "jobs.sqlite"
        self.store = JobStore(self.path)
        self.store.register_running("first", "same-job")

    def test_job_identity_is_tenant_scoped_and_immutable(self):
        self.assertEqual(self.store.claim_cancellation("other", "same-job"), (None, False))
        self.assertEqual(self.store.get("first", "same-job"), "RUNNING")
        self.store.register_running("other", "same-job")
        self.assertEqual(self.store.claim_cancellation("other", "same-job"), ("CANCELLING", True))
        self.assertEqual(self.store.get("first", "same-job"), "RUNNING")
        with self.assertRaises(sqlite3.IntegrityError):
            self.store.register_running("first", "same-job")

    def test_only_one_concurrent_caller_claims_teardown(self):
        gate = Barrier(4, timeout=3)

        def claim(_):
            client = JobStore(self.path)
            gate.wait()
            return client.claim_cancellation("first", "same-job")

        with ThreadPoolExecutor(max_workers=4) as callers:
            outcomes = list(callers.map(claim, range(4)))
        self.assertEqual(outcomes.count(("CANCELLING", True)), 1)
        self.assertEqual(outcomes.count(("CANCELLING", False)), 3)

    def test_completed_job_cannot_be_cancelled(self):
        self.assertTrue(self.store.mark_completed("first", "same-job"))
        self.assertEqual(self.store.claim_cancellation("first", "same-job"), ("COMPLETED", False))

    def test_unresolved_claim_is_visible_after_reopening(self):
        self.assertEqual(self.store.claim_cancellation("first", "same-job"), ("CANCELLING", True))
        self.assertEqual(JobStore(self.path).claim_cancellation("first", "same-job"), ("CANCELLING", False))
        self.assertFalse(self.store.mark_completed("first", "same-job"))

    def test_cancellation_requires_positive_teardown_observation(self):
        with self.assertRaises(sqlite3.IntegrityError):
            self.store.resolve_cancellation("first", "same-job", observed=True)
        self.store.claim_cancellation("first", "same-job")
        self.assertEqual(self.store.resolve_cancellation("first", "same-job", observed=False), "CANCEL_BLOCKED")
        self.assertEqual(JobStore(self.path).claim_cancellation("first", "same-job"), ("CANCEL_BLOCKED", False))
        with self.assertRaises(sqlite3.IntegrityError):
            self.store.resolve_cancellation("first", "same-job", observed=True)

    def test_verified_cancellation_stays_terminal_across_reopening(self):
        self.store.claim_cancellation("first", "same-job")
        self.assertEqual(self.store.resolve_cancellation("first", "same-job", observed=True), "CANCELLED")
        self.assertEqual(JobStore(self.path).claim_cancellation("first", "same-job"), ("CANCELLED", False))
