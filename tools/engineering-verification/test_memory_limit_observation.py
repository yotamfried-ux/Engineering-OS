"""Regressions for exact cgroup attribution and kernel counter parsing."""

from pathlib import Path
import unittest

from isolated_fixture import ObservationBlocked
from memory_limit_observation import cgroup_path, memory_events


class HostAttributionTest(unittest.TestCase):
    def setUp(self):
        self.container = "a" * 64

    def test_accepts_exact_systemd_and_cgroupfs_paths(self):
        for path in (f"/system.slice/docker-{self.container}.scope", f"/docker/{self.container}"):
            with self.subTest(path=path):
                self.assertEqual(cgroup_path(f"0::{path}\n", self.container),
                                 Path(f"/sys/fs/cgroup{path}"))

    def test_refuses_shared_or_wrong_cgroup(self):
        for path in ("/", "/system.slice/docker.service", f"/docker/{'b' * 64}",
                     f"/../docker/{self.container}", f"//docker/{self.container}"):
            with self.subTest(path=path), self.assertRaises(ObservationBlocked):
                cgroup_path(f"0::{path}\n", self.container)

    def test_refuses_mixed_cgroup_hierarchies(self):
        with self.assertRaises(ObservationBlocked):
            cgroup_path(f"0::/docker/{self.container}\n7:memory:/docker/{self.container}\n", self.container)

    def test_extracts_kernel_counter_values_without_ignoring_corruption(self):
        valid = "low 0\nhigh 0\nmax 17\noom 2\noom_kill 1\noom_group_kill 0\n"
        self.assertEqual(memory_events(valid), {"max": 17, "oom": 2, "oom_kill": 1})

    def test_refuses_missing_repeated_and_malformed_counters(self):
        for data in ("max 0\noom 1", "max 0\noom 0\noom_kill 1\noom_kill 2",
                     "max 0\noom 0\noom_kill -1", "max 0\noom 0\noom_kill 1 extra"):
            with self.subTest(data=data), self.assertRaises(ObservationBlocked):
                memory_events(data)
