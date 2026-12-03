import copy
import unittest

from verify_snapshot import CHECKS, EXPECTED, verify


class SnapshotTest(unittest.TestCase):
    def test_exact_backend_state(self):
        verdict = verify({"checks": CHECKS}, EXPECTED)
        self.assertEqual(verdict["fixture_checks"], 12)
        self.assertFalse(verdict["release_authorized"])

    def test_missing_or_duplicate_check_blocks(self):
        for checks in (CHECKS[:-1], CHECKS[:-1] + CHECKS[:1]):
            with self.assertRaisesRegex(ValueError, "FIXTURE_CHECKS_UNVERIFIED"):
                verify({"checks": checks}, EXPECTED)

    def test_cross_tenant_mutation_or_rollback_leak_not_accepted(self):
        for rows in ([*EXPECTED["rows"], ["fixture_tenant_a", 104, 1]],
                     [*EXPECTED["rows"][:-1], ["fixture_tenant_b", 201, 9]]):
            snapshot = dict(EXPECTED, rows=rows)
            with self.assertRaisesRegex(ValueError, "BACKEND_STATE_MISMATCH"):
                verify({"checks": CHECKS}, snapshot)

    def test_different_controls_and_roles_are_not_qualified(self):
        for key, value in (("row_security_forced", False), ("listen_addresses", "*"),
                           ("server_version_num", 170013)):
            with self.assertRaisesRegex(ValueError, "BACKEND_STATE_MISMATCH"):
                verify({"checks": CHECKS}, dict(EXPECTED, **{key:value}))
        snapshot = copy.deepcopy(EXPECTED)
        snapshot["fixture_roles"][0][2] = True
        with self.assertRaisesRegex(ValueError, "BACKEND_STATE_MISMATCH"):
            verify({"checks": CHECKS}, snapshot)
