import os
import sys
import tempfile
import unittest
from pathlib import Path

from pgtap_process_capture import capture_and_admit

GOOD = 'a.sql .. ok\nFiles=1, Tests=3, 1 wallclock secs\nResult: PASS\n'


class CaptureTest(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)

    def capture(self, snippet, **overrides):
        options = dict(expected_files=1, expected_tests=3, timeout_seconds=3,
                       max_bytes=4096, cwd=Path(self.directory.name), env={})
        options.update(overrides)
        return capture_and_admit((sys.executable, '-I', '-c', snippet), **options)

    def test_real_exit_zero_and_complete_summary(self):
        import hashlib
        r = self.capture(f'print({GOOD!r}, end="")')
        self.assertEqual(r['status'], 'SUMMARY_COMPLETE')
        self.assertEqual(r['exit_code'], 0)
        self.assertEqual(r['log_sha256'], hashlib.sha256(GOOD.encode()).hexdigest())
        self.assertEqual(r['log'], GOOD.encode())
        self.assertFalse(r['target_credit'])

    def test_false_success_with_real_exit_failure(self):
        r = self.capture(f'print({GOOD!r}, end=""); raise SystemExit(7)')
        self.assertEqual((r['status'], r['exit_code']), ('PROCESS_FAILED', 7))
        self.assertFalse(r['target_credit'])

    def test_incomplete_wrong_counts_skip_and_todo(self):
        for log in (GOOD.replace('Tests=3', 'Tests=2'), 'a.sql .. ok\n',
                    GOOD + 'ok 3 # SKIP unavailable\n', GOOD + 'ok 3 # TODO later\n',
                    GOOD + 'not ok 2\n', GOOD + GOOD):
            with self.subTest(log=log):
                r = self.capture(f'print({log!r}, end="")')
                self.assertEqual(r['status'], 'EVIDENCE_BLOCKED')
                self.assertEqual(r['exit_code'], 0)

    def test_stderr_failure_cannot_be_hidden(self):
        r = self.capture(f'import sys; print({GOOD!r}, end=""); print("not ok 3", file=sys.stderr)')
        self.assertEqual(r['status'], 'EVIDENCE_BLOCKED')

    def test_output_limit_cannot_pass(self):
        r = self.capture(f'print({GOOD!r}, end=""); print("x"*10000)', max_bytes=256)
        self.assertEqual((r['status'], r['reason']), ('EVIDENCE_BLOCKED', 'OUTPUT_LIMIT'))
        self.assertLessEqual(len(r['log']), 256)

    def test_deadline_cannot_pass(self):
        r = self.capture(f'import time; print({GOOD!r}, end="", flush=True); time.sleep(5)', timeout_seconds=0.15)
        self.assertEqual((r['status'], r['reason']), ('EVIDENCE_BLOCKED', 'TIMEOUT'))

    def test_missing_expectations_do_not_launch(self):
        marker = str(Path(self.directory.name) / 'launched')
        with self.assertRaises(ValueError):
            self.capture(f'open({marker!r}, "w").close()', expected_tests=0)
        self.assertFalse(Path(marker).exists())

    def test_no_inherited_environment(self):
        os.environ['EOS_CAPTURE_TEST_SENTINEL'] = 'not-for-child'
        self.addCleanup(os.environ.pop, 'EOS_CAPTURE_TEST_SENTINEL', None)
        r = self.capture(f'import os; assert "EOS_CAPTURE_TEST_SENTINEL" not in os.environ; print({GOOD!r}, end="")')
        self.assertEqual(r['status'], 'SUMMARY_COMPLETE')

    def test_unavailable_executable(self):
        r = capture_and_admit(('/no/such/eos-executable',), expected_files=1,
                              expected_tests=3, timeout_seconds=1, max_bytes=4096,
                              cwd=Path(self.directory.name), env={})
        self.assertEqual((r['status'], r['reason']), ('EVIDENCE_BLOCKED', 'LAUNCH_FAILED'))
        self.assertIsNone(r['exit_code'])


if __name__ == '__main__':
    unittest.main()
