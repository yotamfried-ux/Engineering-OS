import sys
import unittest

from isolated_fixture import ObservationBlocked, bounded_stdout


class BoundedCaptureTest(unittest.TestCase):
    def test_small_output_and_actual_exit(self):
        output, status = bounded_stdout(
            [sys.executable, "-c", "import sys; print('fixture'); sys.exit(1)"],
            timeout=2, byte_limit=64,
        )
        self.assertEqual((output, status), (b"fixture\n", 1))

    def test_excess_output_is_blocked(self):
        with self.assertRaisesRegex(ObservationBlocked, "OUTPUT_LIMIT"):
            bounded_stdout([sys.executable, "-c", "print('x' * 10000)"],
                           timeout=2, byte_limit=32)

    def test_timeout_is_blocked(self):
        with self.assertRaisesRegex(ObservationBlocked, "ATTACH_TIMEOUT"):
            bounded_stdout([sys.executable, "-c", "import time; time.sleep(10)"],
                           timeout=0.05, byte_limit=64)


if __name__ == "__main__":
    unittest.main()
