"""Observe fixed Docker fixture descendants before and after a host deadline."""

import json
from pathlib import Path
import shutil
import sys
import tempfile
import time
import uuid

from isolated_fixture import ObservationBlocked, _IMAGE, _OPTIONS, _ROOT, _command


_WORKER = _ROOT / "runner-boundary" / "descendant_worker.py"
_MOUNTED_WORKER = "/fixture/descendant_worker.py"
_READY = b"EOS_DESCENDANT_TREE_READY"
_ROLES = ("parent", "child", "grandchild")
_DEADLINE_SECONDS = 5


def parse_tree(text: str, init_pid: int) -> dict[str, int]:
    """Require the complete known Docker init, parent, child, grandchild chain."""
    candidates = {}
    parents = {}
    for row in text.splitlines()[1:]:
        fields = row.split(None, 2)
        if len(fields) != 3 or not fields[0].isdecimal() or not fields[1].isdecimal():
            raise ObservationBlocked("PROCESS_TREE_UNVERIFIED")
        pid, parent = map(int, fields[:2])
        if pid in parents:
            raise ObservationBlocked("PROCESS_TREE_UNVERIFIED")
        parents[pid] = parent
        argv = fields[2].split()
        if (pid != init_pid and len(argv) >= 3 and Path(argv[0]).name.startswith("python")
                and argv[-2] == _MOUNTED_WORKER and argv[-1] in _ROLES):
            if argv[-1] in candidates:
                raise ObservationBlocked("PROCESS_TREE_UNVERIFIED")
            candidates[argv[-1]] = pid
    if (len(parents) != 4 or init_pid not in parents or set(candidates) != set(_ROLES)):
        raise ObservationBlocked("PROCESS_TREE_UNVERIFIED")
    ancestor = init_pid
    for role in _ROLES:
        pid = candidates[role]
        if parents[pid] != ancestor:
            raise ObservationBlocked("PROCESS_TREE_UNVERIFIED")
        ancestor = pid
    return {"init": init_pid, **candidates}


def process_start(stat_line: str) -> int:
    """Read field 22 of Linux /proc/PID/stat after the parenthesized comm."""
    _, separator, tail = stat_line.rpartition(")")
    fields = tail.split()
    if not separator or len(fields) < 20 or not fields[19].isdecimal():
        raise ObservationBlocked("PROCESS_IDENTITY_UNVERIFIED")
    return int(fields[19])


def _identity(pid: int) -> int | None:
    try:
        return process_start(Path(f"/proc/{pid}/stat").read_text())
    except (FileNotFoundError, ProcessLookupError):
        return None
    except OSError as exc:
        raise ObservationBlocked("HOST_PROCESS_OBSERVER_UNAVAILABLE") from exc


def _still_observed(identities: dict[str, tuple[int, int]]) -> set[str]:
    return {role for role, (pid, start) in identities.items() if _identity(pid) == start}


def start_tree(docker, name, stage):
    stage.chmod(0o755)
    path = stage / _WORKER.name
    path.write_bytes(_WORKER.read_bytes())
    path.chmod(0o644)
    _command([*docker, "container", "create", "--name", name, *_OPTIONS,
              "--mount", f"type=bind,source={stage},target=/fixture,readonly",
              _IMAGE, "python", "-IB", _MOUNTED_WORKER, "parent"], timeout=60)
    _command([*docker, "container", "start", name])
    return time.monotonic()


def snapshot_tree(docker, name, deadline):
    while time.monotonic() < deadline:
        logs = _command([*docker, "container", "logs", "--tail", "5", name], timeout=2)
        if _READY in logs.splitlines():
            break
        time.sleep(0.1)
    else:
        raise ObservationBlocked("FIXTURE_START_UNOBSERVED")
    pid = int(_command([*docker, "container", "inspect", "--format", "{{.State.Pid}}", name]))
    top = _command([*docker, "container", "top", name, "-eo", "pid,ppid,args"], timeout=2)
    identities = {}
    for role, process in parse_tree(top.decode(), pid).items():
        start = _identity(process)
        if start is None:
            raise ObservationBlocked("PROCESS_IDENTITY_UNVERIFIED")
        identities[role] = (process, start)
    if time.monotonic() >= deadline:
        raise ObservationBlocked("PROCESS_SNAPSHOT_MISSED_DEADLINE")
    return identities


def terminate_tree(docker, name, identities, *, container_id=None):
    if _still_observed(identities) != identities.keys():
        raise ObservationBlocked("PRE_STOP_PROCESS_IDENTITY_CHANGED")
    target = name if container_id is None else container_id
    _command([*docker, "container", "kill", "--signal", "SIGKILL", target])
    state = json.loads(_command([*docker, "container", "inspect", "--format", "{{json .State}}", target]))
    if state["Running"] or state["OOMKilled"] or state["ExitCode"] != 137:
        raise ObservationBlocked("STOP_EXIT_UNVERIFIED")
    _command([*docker, "container", "rm", target])
    cleanup_deadline = time.monotonic() + 3
    while _still_observed(identities):
        if time.monotonic() >= cleanup_deadline:
            raise ObservationBlocked("DESCENDANTS_STILL_OBSERVED")
        time.sleep(0.05)
    if _command([*docker, "container", "ls", "-aq", "--filter", f"name=^/?{name}$"]).strip():
        raise ObservationBlocked("CONTAINER_CLEANUP_FAILED")
    return {"roles_observed_before_stop": list(identities), "verified_absent_after_stop": list(identities),
            "signal_requested": "SIGKILL", "exit_code": state["ExitCode"], "container_removed": True}


def observe() -> dict:
    client = shutil.which("docker")
    if client is None:
        raise ObservationBlocked("DOCKER_CLIENT_UNAVAILABLE")
    docker = [client, "--host", "unix:///var/run/docker.sock"]
    driver = _command([*docker, "info", "--format", "{{.CgroupDriver}}/{{.CgroupVersion}}"]).decode().strip()
    report = {"scope": "bounded self-authored timeout fixture", "host_cgroup": driver,
              "revision": _command(["git", "-C", _ROOT, "rev-parse", "HEAD"]).decode().strip(),
              "release_authorized": False}
    if driver not in ("systemd/2", "cgroupfs/2"):
        return {**report, "status": "UNQUALIFIED_HOST_OBSERVER", "workload_started": False}
    name = "eos-descendant-" + uuid.uuid4().hex
    with tempfile.TemporaryDirectory(prefix="eos-descendant-input-") as directory:
        stage = Path(directory).resolve()
        try:
            started = start_tree(docker, name, stage)
            deadline = started + _DEADLINE_SECONDS
            identities = snapshot_tree(docker, name, deadline)
            time.sleep(max(0, deadline - time.monotonic()))
            stop_at = time.monotonic()
            observations = terminate_tree(docker, name, identities)
            return {**report, "status": "FIXTURE_DESCENDANTS_REMOVED", "workload_started": True,
                    "deadline_ms": _DEADLINE_SECONDS * 1000,
                    "stop_requested_at_ms": int((stop_at - started) * 1000), **observations}
        finally:
            _command([*docker, "container", "rm", "-f", name], allow_failure=True)


if __name__ == "__main__":
    try:
        result = observe()
    except ObservationBlocked as exc:
        print(json.dumps({"status": "BLOCKED", "reason": str(exc), "release_authorized": False},
                         sort_keys=True))
        sys.exit(1)
    print(json.dumps(result, sort_keys=True))
    sys.exit(0 if result["status"] == "FIXTURE_DESCENDANTS_REMOVED" else 2)
