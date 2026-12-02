from pathlib import Path
import tempfile
import unittest

from resource_probe import read_quota


class QuotaObservationTest(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.root = Path(scratch.name)

    def put(self, name, content):
        (self.root / name).write_text(content + "\n")

    def test_expected_cgroup_v2_controller_values(self):
        self.put("cpu.max", "25000 100000")
        self.put("memory.max", "134217728")
        self.put("pids.max", "8")
        observed = read_quota(self.root)
        self.assertEqual(observed["matches"], {"cpu": True, "memory": True, "pids": True})

    def test_missing_unlimited_and_different_values_do_not_match(self):
        self.put("cpu.max", "max 100000")
        self.put("memory.max", "268435456")
        observed = read_quota(self.root)
        self.assertEqual(observed["matches"], {"cpu": False, "memory": False, "pids": False})
        self.assertEqual(observed["limits"], {"cpu": "max 100000", "memory": "268435456", "pids": None})

    def test_malformed_values_are_not_reported_as_enforced(self):
        self.put("cpu.max", "25000 unexpected")
        self.put("memory.max", "none")
        self.put("pids.max", "8 9")
        self.assertEqual(read_quota(self.root)["matches"],
                         {"cpu": False, "memory": False, "pids": False})
