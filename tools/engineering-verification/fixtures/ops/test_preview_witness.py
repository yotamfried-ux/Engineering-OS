"""Native IPC controls for an offline preview routing oracle. No HTTP or TCP."""
import os
import socket
import subprocess
import sys
import unittest

FIXTURE_BYTES = b"synthetic-preview-request"
CHILD = """
import os, sys
kind, destination, fd = sys.argv[1:]
if kind != 'preview' or destination != 'sandbox-fixture':
    raise SystemExit(42)
os.write(int(fd), b'synthetic-preview-request')
"""

def observe(kind, destination, *, wiring_fault=False):
    # Anonymous Unix socket pairs are the only two possible sinks.
    scratch_read, scratch_write = socket.socketpair(socket.AF_UNIX, socket.SOCK_SEQPACKET)
    denied_read, denied_write = socket.socketpair(socket.AF_UNIX, socket.SOCK_SEQPACKET)
    with scratch_read, scratch_write, denied_read, denied_write:
        # Test-only mutation directs a synthetic marker into the wrong pipe.
        out = denied_write if wiring_fault else scratch_write
        result = subprocess.run(
            [sys.executable, "-I", "-c", CHILD, kind, destination, str(out.fileno())],
            pass_fds=(out.fileno(),), capture_output=True, timeout=3, check=False,
            env={"PATH": os.defpath},
        )
        scratch_write.close()
        denied_write.close()
        scratch_read.settimeout(1)
        denied_read.settimeout(1)
        return result.returncode, scratch_read.recv(128), denied_read.recv(128)


def verify(observed, *, should_route):
    code, scratch, denied = observed
    if denied:
        raise ValueError("ISOLATION_WITNESS_OBSERVED_WRONG_SINK")
    if should_route and (code, scratch) == (0, FIXTURE_BYTES):
        return
    if not should_route and (code, scratch) == (42, b""):
        return
    raise ValueError("PREVIEW_FIXTURE_OBSERVATION_MISMATCH")


class PreviewWitnessTests(unittest.TestCase):
    def test_intended_sandbox_receives_the_request(self):
        verify(observe("preview", "sandbox-fixture"), should_route=True)

    def test_missing_destination_is_blocked(self):
        verify(observe("preview", ""), should_route=False)

    def test_forbidden_synthetic_destination_is_blocked(self):
        verify(observe("preview", "denied-fixture"), should_route=False)

    def test_wrong_mode_is_blocked(self):
        verify(observe("other", "sandbox-fixture"), should_route=False)

    def test_independent_witness_detects_improper_synthetic_wiring(self):
        with self.assertRaisesRegex(ValueError, "WRONG_SINK"):
            verify(observe("preview", "sandbox-fixture", wiring_fault=True), should_route=True)


if __name__ == "__main__":
    unittest.main(verbosity=2)
