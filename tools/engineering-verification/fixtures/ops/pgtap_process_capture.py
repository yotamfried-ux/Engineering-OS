"""Internal POSIX research adapter; target launch requires separate admission.

Only trusted runner code may supply argv, environment, cwd and frozen totals.
Not a public endpoint, sandbox, tool identity check or target authorization.
"""
import hashlib
import math
import os
import selectors
import signal
import subprocess
import time

from pgtap_evidence_gate import EvidenceBlocked, admit


def capture_and_admit(argv, *, expected_files, expected_tests, timeout_seconds,
                      max_bytes, cwd, env):
    if (type(expected_files) is not int or type(expected_tests) is not int
            or not 0 < expected_files <= expected_tests):
        raise ValueError('PGTAP_EXPECTATIONS_NOT_FROZEN')
    if (type(timeout_seconds) not in (int, float) or not math.isfinite(timeout_seconds)
            or timeout_seconds <= 0 or type(max_bytes) is not int
            or not 0 < max_bytes <= 2_000_000):
        raise ValueError('INVALID_CAPTURE_LIMITS')
    if (not isinstance(argv, tuple) or not argv or
            not all(isinstance(arg, str) and '\x00' not in arg for arg in argv)
            or not os.path.isabs(argv[0]) or not isinstance(env, dict)):
        raise ValueError('TRUSTED_LAUNCH_CONTEXT_REQUIRED')

    log = bytearray()

    def report(status, exit_code=None, reason=None):
        data = bytes(log)
        return {'status': status, 'exit_code': exit_code, 'reason': reason,
                'log': data, 'log_sha256': hashlib.sha256(data).hexdigest(),
                'target_credit': False, 'release_authorized': False}

    deadline = time.monotonic() + timeout_seconds
    try:
        proc = subprocess.Popen(argv, cwd=cwd, env=env, stdin=subprocess.DEVNULL,
                                stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                shell=False, start_new_session=True)
    except OSError:
        return report('EVIDENCE_BLOCKED', reason='LAUNCH_FAILED')

    reason = None
    try:
        with selectors.DefaultSelector() as selector:
            selector.register(proc.stdout, selectors.EVENT_READ)
            while True:
                remaining = deadline - time.monotonic()
                if remaining <= 0 or not selector.select(remaining):
                    reason = 'TIMEOUT'
                    break
                chunk = os.read(proc.stdout.fileno(), min(65536, max_bytes - len(log) + 1))
                if not chunk:
                    break
                if len(log) + len(chunk) > max_bytes:
                    log.extend(chunk[:max_bytes - len(log)])
                    reason = 'OUTPUT_LIMIT'
                    break
                log.extend(chunk)
        if reason is None:
            try:
                proc.wait(timeout=max(0, deadline - time.monotonic()))
            except subprocess.TimeoutExpired:
                reason = 'TIMEOUT'
    except OSError:
        reason = 'CAPTURE_IO_ERROR'
    finally:
        if reason is not None or proc.poll() is None:
            try:
                os.killpg(proc.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            proc.wait()
        proc.stdout.close()

    if reason is not None:
        return report('EVIDENCE_BLOCKED', proc.returncode, reason)
    if proc.returncode != 0:
        return report('PROCESS_FAILED', proc.returncode, 'NATIVE_NONZERO_EXIT')
    try:
        decoded = bytes(log).decode('utf-8', errors='strict')
        admit(proc.returncode, decoded, expected_files=expected_files,
              expected_tests=expected_tests)
    except UnicodeDecodeError:
        return report('EVIDENCE_BLOCKED', proc.returncode, 'INVALID_LOG_ENCODING')
    except EvidenceBlocked as error:
        return report('EVIDENCE_BLOCKED', proc.returncode, str(error))
    return report('SUMMARY_COMPLETE', proc.returncode)
