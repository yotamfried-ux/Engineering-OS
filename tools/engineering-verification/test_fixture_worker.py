"""Check the supervisor's real subprocess and process-group controls."""

from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import time
import unittest

from fixture_dispatch import WorkerUncertain
from fixture_worker import collect_worker


class WorkerSupervisorTest(unittest.TestCase):
    def test_collects_one_valid_reply(self):
        result = collect_worker([sys.executable, "-c", 'print("{\\"ok\\":true}")'], timeout=3)
        self.assertEqual(result, {"ok": True})

    def test_rejects_untrusted_output_or_nonzero_exit(self):
        for source in ('print("invalid")', 'print("NaN")', "raise SystemExit(7)", 'print("x" * 4096)'):
            with self.subTest(source=source), self.assertRaises(WorkerUncertain):
                collect_worker([sys.executable, "-c", source], timeout=3, byte_limit=128)

    def test_deadline_stops_worker_and_same_group_child(self):
        with TemporaryDirectory() as directory:
            marker = Path(directory) / "identities"
            source = """
from pathlib import Path
import os, subprocess, sys, time
child = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(25)"])
Path(sys.argv[1]).write_text(f"{os.getpid()} {child.pid}")
time.sleep(25)
"""
            with self.assertRaises(WorkerUncertain):
                collect_worker([sys.executable, "-c", source, str(marker)], timeout=1.2)
            parent, child = map(int, marker.read_text().split())

            def inactive(pid):
                try:
                    stat = Path(f"/proc/{pid}/stat").read_text()
                except FileNotFoundError:
                    return True
                return stat.rpartition(")")[2].split()[0] == "Z"

            deadline = time.monotonic() + 2
            while not (inactive(parent) and inactive(child)) and time.monotonic() < deadline:
                time.sleep(0.03)
            self.assertTrue(inactive(parent))
            self.assertTrue(inactive(child))
