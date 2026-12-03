"""Fixed, bounded allocation fixture for a prequalified disposable cgroup."""

import mmap
import os
from pathlib import Path
import signal
import subprocess
import sys
import time


_LIMIT = 64 * 1024 * 1024
_CHUNK = 4 * 1024 * 1024
_MAX_CHUNKS = 24
_CGROUP = Path("/sys/fs/cgroup")
_SIGNALS = set()


def _remember(number, _frame):
    _SIGNALS.add(number)


def _wait_for(number):
    until = time.monotonic() + 12
    while number not in _SIGNALS:
        if time.monotonic() >= until:
            raise SystemExit("MEMORY_FIXTURE_GATE_TIMEOUT")
        time.sleep(0.02)


def _verify():
    if (os.geteuid() == 0 or (_CGROUP / "memory.max").read_text().strip() != str(_LIMIT)
            or (_CGROUP / "memory.swap.max").read_text().strip() != "0"):
        raise SystemExit("MEMORY_FIXTURE_PROFILE_REJECTED")


def _allocate():
    # Writing each page ensures the kernel charges it to this cgroup.
    allocations = []
    for _ in range(_MAX_CHUNKS):
        chunk = bytearray(_CHUNK)
        for offset in range(0, len(chunk), mmap.PAGESIZE):
            chunk[offset] = 1
        allocations.append(chunk)
    raise SystemExit("MEMORY_FIXTURE_ALLOCATION_SURVIVED")


def main():
    _verify()
    signal.signal(signal.SIGUSR1, _remember)
    mode = sys.argv[1:]
    if mode in (["child"], ["direct"]):
        print("EOS_MEMORY_CHILD_READY" if mode == ["child"] else "EOS_MEMORY_DIRECT_READY", flush=True)
        _wait_for(signal.SIGUSR1)
        if mode == ["direct"]:
            print("EOS_MEMORY_DIRECT_PRESSURE", flush=True)
        _allocate()

    if mode:
        raise SystemExit("MEMORY_FIXTURE_MODE_INVALID")
    signal.signal(signal.SIGUSR2, _remember)
    child = subprocess.Popen([sys.executable, "-IB", __file__, "child"], stdin=subprocess.DEVNULL)
    try:
        _wait_for(signal.SIGUSR1)
        child.send_signal(signal.SIGUSR1)
        if child.wait(timeout=8) != -signal.SIGKILL:
            raise SystemExit("MEMORY_FIXTURE_CHILD_EXIT_MISMATCH")
        print("EOS_MEMORY_CHILD_REAPED", flush=True)
        _wait_for(signal.SIGUSR2)
    finally:
        if child.poll() is None:
            child.kill()
            child.wait(timeout=2)


if __name__ == "__main__":
    main()
