"""Regressions for guarded recovery identity, lease and witness persistence."""

from dataclasses import replace
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from cancellation_recovery import (Binding, CoordinatorBusy, RecoveryJournal, _expected_witness, reconcile)
from cancellation_recovery_observation import _worker_command
from isolated_fixture import ObservationBlocked


class RecoveryJournalTest(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.directory = Path(directory.name)
        self.journal = RecoveryJournal(self.directory, create=True)
        self.binding = Binding("a" * 64, "eos-cancel-recovery-" + "b" * 32, "c" * 36,
                               {"init": (1, 123), "parent": (2, 124), "child": (3, 125), "grandchild": (4, 126)})
        self.journal.register("owner", "job", self.binding)

    def test_read_is_scoped_to_exact_job_and_tenant(self):
        self.assertEqual(self.journal.read("owner", "job"), (self.binding, None))
        with self.assertRaisesRegex(ObservationBlocked, "BINDING_MISSING"):
            self.journal.read("other", "job")
        with self.assertRaisesRegex(ObservationBlocked, "BINDING_MISSING"):
            self.journal.read("owner", "other")

    def test_binding_rejects_incomplete_duplicate_or_wrong_process_details(self):
        for changes in ({"child": (2, 128)}, {"child": (3, True)}, {"parent": (2, 0)}):
            with self.subTest(changes=changes), self.assertRaisesRegex(ObservationBlocked, "BINDING_INVALID"):
                invalid = replace(self.binding, identities={**self.binding.identities, **changes})
                Binding.parse(invalid.serialize())
        with self.assertRaisesRegex(ObservationBlocked, "BINDING_INVALID"):
            Binding.parse(replace(self.binding, container_name="unmanaged").serialize())

    def test_live_owner_excludes_a_second_coordinator_before_any_docker_action(self):
        with self.journal.lease(), patch("cancellation_recovery._command") as docker:
            with self.assertRaises(CoordinatorBusy):
                reconcile(RecoveryJournal(self.directory), [], "owner", "job")
            docker.assert_not_called()
        self.assertEqual(self.journal.store.get("owner", "job"), "RUNNING")

    def test_different_host_blocks_before_docker_is_accessed(self):
        self.journal.store.claim_cancellation("owner", "job")
        with patch("cancellation_recovery.boot_identity", return_value="d" * 36):
            with patch("cancellation_recovery._command") as docker:
                result = reconcile(self.journal, [], "owner", "job")
                docker.assert_not_called()
        self.assertEqual(result, {"state": "CANCEL_BLOCKED", "action": "BLOCKED",
                                  "reason": "CANCEL_RECOVERY_HOST_CHANGED"})

    def test_partial_or_unbound_witness_cannot_be_stored(self):
        with self.assertRaisesRegex(ObservationBlocked, "WITNESS_INVALID"):
            self.journal.record("owner", "job", self.binding, {"container_removed": True})
        other = replace(self.binding, container_id="d" * 64)
        with self.assertRaisesRegex(ObservationBlocked, "WITNESS_CONFLICT"):
            self.journal.record("owner", "job", other, _expected_witness(other)["observation"])

    def test_exact_witness_survives_reopening_without_mutating_pending_state(self):
        self.journal.store.claim_cancellation("owner", "job")
        witness = _expected_witness(self.binding)
        self.journal.record("owner", "job", self.binding, witness["observation"])
        reopened = RecoveryJournal(self.directory)
        self.assertEqual(reopened.store.get("owner", "job"), "CANCELLING")
        exact, stored = reopened.read("owner", "job")
        self.assertEqual(exact, self.binding)
        self.assertEqual(json.loads(stored), witness)

    def test_fresh_coordinator_can_import_sibling_modules(self):
        docker = self.directory / "docker"
        docker.write_text("#!/bin/sh\nexit 1\n", encoding="ascii")
        docker.chmod(0o700)
        run = subprocess.run(_worker_command("recover", self.directory, "before_stop"),
                             cwd=self.directory, env={"PATH": str(self.directory)},
                             capture_output=True, text=True, timeout=5)
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertEqual(json.loads(run.stdout), {"state": None, "action": "NO_TRANSITION"})
