"""Bounded observations of cgroup v2 for one trusted disposable process."""

import errno
import json
from pathlib import Path
import subprocess
import sys
import time


_CGROUP = Path("/sys/fs/cgroup")
_FILES = {"cpu": "cpu.max", "memory": "memory.max", "pids": "pids.max"}
_EXPECTED = {"cpu": "25000 100000", "memory": "134217728", "pids": "8"}
_ALLOCATION_BYTES = 8 * 1024 * 1024


def _read(path):
    try:
        with path.open(encoding="ascii") as reader:
            value = reader.read(1025)
    except (OSError, UnicodeError):
        return None
    return value.strip() if len(value) <= 1024 else None


def read_quota(root):
    limits = {key: _read(root / name) for key, name in _FILES.items()}
    return {"limits": limits, "matches": {key: limits[key] == value for key, value in _EXPECTED.items()}}


def _metric(root, filename, field=None):
    raw = _read(root / filename)
    if raw is None:
        return None
    if field is not None:
        values = [line.split(maxsplit=1) for line in raw.splitlines()]
        raw = next((pieces[1] for pieces in values if len(pieces) == 2 and pieces[0] == field), "")
    return int(raw) if raw.isdecimal() else None


def _delta(before, after):
    return None if before is None or after is None else after - before


def observe_cpu(root):
    before = _metric(root, "cpu.stat", "nr_throttled")
    until = time.monotonic() + 0.65
    while time.monotonic() < until:
        pass
    return _delta(before, _metric(root, "cpu.stat", "nr_throttled"))


def observe_memory(root):
    before = _metric(root, "memory.current")
    allocation = bytearray(_ALLOCATION_BYTES)
    for i in range(0, len(allocation), 4096):
        allocation[i] = 1
    return _delta(before, _metric(root, "memory.current"))


def observe_pids(root):
    before = _metric(root, "pids.events", "max")
    children = []
    denied = False
    cleaned = False
    try:
        for _ in range(8):
            try:
                children.append(subprocess.Popen(
                    [sys.executable, "-IB", "-c", "import time; time.sleep(2)"],
                    stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                ))
            except OSError as exc:
                if exc.errno != errno.EAGAIN:
                    raise
                denied = True
                break
        events = _delta(before, _metric(root, "pids.events", "max"))
    finally:
        for child in children:
            child.terminate()
        for child in children:
            try:
                child.wait(timeout=2)
            except subprocess.TimeoutExpired:
                child.kill()
                child.wait(timeout=2)
        cleaned = all(child.poll() is not None for child in children)
    return {"fork_denied": denied, "pids_events_delta": events,
            "children_started": len(children), "children_reaped": cleaned}


def main():
    quota = read_quota(_CGROUP)
    result = {**quota, "scope": "bounded research fixture cgroup v2 observation",
              "pressure_executed": False, "release_authorized": False}
    if not all(quota["matches"].values()):
        print(json.dumps({**result, "status": "UNQUALIFIED_CONTROLLERS"}, sort_keys=True))
        return 2
    throttle = observe_cpu(_CGROUP)
    memory = observe_memory(_CGROUP)
    pids = observe_pids(_CGROUP)
    verified = (throttle is not None and throttle > 0 and memory is not None
                and memory >= _ALLOCATION_BYTES // 2 and pids["fork_denied"]
                and pids["pids_events_delta"] is not None and pids["pids_events_delta"] > 0
                and pids["children_reaped"])
    print(json.dumps({**result, "pressure_executed": True, "cpu_throttle_delta": throttle,
                      "memory_current_delta": memory, **pids,
                      "status": "FIXTURE_RESOURCE_OBSERVED" if verified else "INSUFFICIENT_OBSERVATION"},
                     sort_keys=True))
    return int(not verified)


if __name__ == "__main__":
    sys.exit(main())
