"""Verify bounded memory enforcement using live host cgroup and process evidence."""

import json
from pathlib import Path, PurePosixPath
import re
import shutil
import sys
import tempfile
import time
import uuid

from descendant_observation import _identity
from isolated_fixture import ObservationBlocked, _IMAGE, _ROOT, _command, _inspect


_LIMIT = 64 * 1024 * 1024
_WORKER = _ROOT / "runner-boundary" / "memory_limit_worker.py"
_MOUNTED_WORKER = "/fixture/memory_limit_worker.py"
_CGROUP = Path("/sys/fs/cgroup")
_METRICS = ("max", "oom", "oom_kill")
_OPTIONS = (
    "--pull=never", "--network", "none", "--user", "pwuser", "--cap-drop", "ALL",
    "--security-opt", "no-new-privileges", "--read-only", "--memory", "64m", "--memory-swap", "64m",
    "--cpus", ".5", "--pids-limit", "8", "--cgroupns", "private",
)


def _require(condition, code):
    if not condition:
        raise ObservationBlocked(code)


def cgroup_path(raw, container_id):
    _require(re.fullmatch(r"[a-f0-9]{64}", container_id), "MEMORY_CONTAINER_ID_INVALID")
    entries = raw.splitlines()
    _require(len(entries) == 1 and entries[0].startswith("0::/"), "MEMORY_CGROUP_PATH_UNVERIFIED")
    relative = entries[0][3:]
    path = PurePosixPath(relative)
    _require(path.root == "/" and path.name in (container_id, f"docker-{container_id}.scope")
             and ".." not in path.parts and str(path) == relative, "MEMORY_CGROUP_PATH_UNVERIFIED")
    return _CGROUP.joinpath(*path.parts[1:])


def memory_events(raw):
    counters = {}
    for line in raw.splitlines():
        tokens = line.split()
        _require(len(tokens) == 2 and tokens[0] not in counters
                 and re.fullmatch(r"[0-9]{1,20}", tokens[1]), "MEMORY_EVENTS_UNVERIFIED")
        counters[tokens[0]] = int(tokens[1])
    _require(set(_METRICS) <= counters.keys(), "MEMORY_EVENTS_UNVERIFIED")
    return {key: counters[key] for key in _METRICS}


def _wait_for(predicate, code, seconds=6):
    until = time.monotonic() + seconds
    while time.monotonic() < until:
        value = predicate()
        if value:
            return value
        time.sleep(0.05)
    raise ObservationBlocked(code)


def _log(docker, identity, marker):
    return marker in _command([*docker, "container", "logs", "--tail", "6", identity], timeout=2).splitlines()


def _host_file(path):
    try:
        with path.open(encoding="ascii") as stream:
            result = stream.read(1025)
    except (OSError, UnicodeError):
        raise ObservationBlocked("MEMORY_HOST_CGROUP_UNAVAILABLE") from None
    _require(len(result) <= 1024, "MEMORY_CGROUP_REPORT_OVERSIZED")
    return result


def _scope(docker, identity, init_pid):
    output = _command([*docker, "container", "top", identity, "-eo", "pid,ppid,args"], timeout=2)
    processes = {}
    for row in output.decode().splitlines()[1:]:
        fields = row.split(None, 2)
        _require(len(fields) == 3 and fields[0].isdecimal() and fields[1].isdecimal(),
                 "MEMORY_HOST_PROCESS_UNVERIFIED")
        pid, parent = map(int, fields[:2])
        args = fields[2].split()
        _require(pid not in processes and len(args) >= 3 and Path(args[0]).name.startswith("python"),
                 "MEMORY_HOST_PROCESS_UNVERIFIED")
        processes[pid] = (parent, args[1:])
    _require(len(processes) == 2 and init_pid in processes, "MEMORY_HOST_PROCESS_UNVERIFIED")
    child_pid = next(pid for pid in processes if pid != init_pid)
    _require(processes[init_pid][1] == ["-IB", _MOUNTED_WORKER]
             and processes[child_pid] == (init_pid, ["-IB", _MOUNTED_WORKER, "child"]),
             "MEMORY_HOST_PROCESS_UNVERIFIED")
    starts = {pid: _identity(pid) for pid in processes}
    _require(all(start is not None for start in starts.values()), "MEMORY_HOST_PROCESS_UNVERIFIED")
    paths = [cgroup_path(_host_file(Path(f"/proc/{pid}/cgroup")), identity) for pid in processes]
    _require(paths[0] == paths[1], "MEMORY_CGROUP_PATH_UNVERIFIED")
    return paths[0], child_pid, starts


def _profile(docker, identity, stage, image_id):
    info = _inspect(docker, identity)
    host = info["HostConfig"]
    mounts = info["Mounts"]
    _require(info["Image"] == image_id and info["Config"]["User"] == "pwuser"
             and host["NetworkMode"] == "none" and host["ReadonlyRootfs"] is True
             and host["Privileged"] is False and host["CapDrop"] == ["ALL"]
             and host["CgroupnsMode"] == "private"
             and any(item.startswith("no-new-privileges") for item in host["SecurityOpt"])
             and (host["Memory"], host["MemorySwap"], host["NanoCpus"], host["PidsLimit"])
             == (_LIMIT, _LIMIT, 500_000_000, 8)
             and len(mounts) == 1 and mounts[0]["Type"] == "bind"
             and mounts[0]["Source"] == str(stage) and mounts[0]["Destination"] == "/fixture"
             and mounts[0]["RW"] is False, "MEMORY_HOST_PROFILE_MISMATCH")


def _host_limits(group):
    limits = {name: _host_file(group / name).strip()
              for name in ("memory.max", "memory.swap.max", "pids.max", "cpu.max")}
    _require(limits == {"memory.max": str(_LIMIT), "memory.swap.max": "0",
                        "pids.max": "8", "cpu.max": "50000 100000"}, "MEMORY_HOST_LIMITS_MISMATCH")
    return limits


def _event_times(docker, identity, start):
    output = _command([*docker, "events", "--since", str(start), "--until", str(time.time()),
                       "--filter", "type=container", "--filter", f"container={identity}",
                       "--filter", "event=oom", "--format", "{{json .}}"], timeout=3)
    events = [json.loads(line) for line in output.splitlines()]
    _require(all(event["Action"] == "oom" and event["Actor"]["ID"] == identity
                 and type(event["timeNano"]) is int for event in events), "MEMORY_DAEMON_EVENTS_INVALID")
    return [event["timeNano"] for event in events]


def _observe_child_pressure(docker, identity):
    start = int(time.time())
    _command([*docker, "container", "start", identity])
    _wait_for(lambda: _log(docker, identity, b"EOS_MEMORY_CHILD_READY"), "MEMORY_CHILD_READY_UNOBSERVED")
    init_pid = _inspect(docker, identity)["State"]["Pid"]
    group, child_pid, starts = _scope(docker, identity, init_pid)
    limits = _host_limits(group)
    initial = memory_events(_host_file(group / "memory.events.local"))
    _require(not any(initial.values()), "MEMORY_BASELINE_ALREADY_PRESSURED")
    current = int(_host_file(group / "memory.current").strip())
    _require(0 < current < _LIMIT, "MEMORY_BASELINE_CHARGE_INVALID")

    _command([*docker, "container", "kill", "--signal", "SIGUSR1", identity])
    _wait_for(lambda: _log(docker, identity, b"EOS_MEMORY_CHILD_REAPED"), "MEMORY_CHILD_OOM_UNOBSERVED")
    final = memory_events(_host_file(group / "memory.events.local"))
    _require(final["max"] > 0 and final["oom"] > 0 and final["oom_kill"] == 1
             and _identity(child_pid) != starts[child_pid] and _identity(init_pid) == starts[init_pid],
             "MEMORY_KERNEL_KILL_UNVERIFIED")
    child_events = _wait_for(lambda: _event_times(docker, identity, start), "MEMORY_DAEMON_OOM_UNOBSERVED")
    _require(len(child_events) == 1, "MEMORY_DAEMON_CHILD_COUNT_MISMATCH")

    _command([*docker, "container", "kill", "--signal", "SIGUSR2", identity])
    exit_code = _command([*docker, "container", "wait", identity], timeout=8).strip()
    _require(exit_code == b"0", "MEMORY_SUPERVISOR_EXIT_UNVERIFIED")
    _wait_for(lambda: all(_identity(pid) != previous for pid, previous in starts.items()),
              "MEMORY_PROCESSES_STILL_OBSERVED")
    return {"host_limits": limits, "baseline_memory_bytes": current,
            "baseline_kernel_events": initial, "child_kernel_events": final,
            "child_container_oom_events": len(child_events), "child_signal": "SIGKILL",
            "supervisor_exit": 0}


def _observe_direct_pressure(docker, identity):
    start = int(time.time())
    _command([*docker, "container", "start", identity])
    _wait_for(lambda: _log(docker, identity, b"EOS_MEMORY_DIRECT_READY"), "MEMORY_DIRECT_READY_UNOBSERVED")
    pid = _inspect(docker, identity)["State"]["Pid"]
    previous = _identity(pid)
    _require(previous is not None, "MEMORY_HOST_PROCESS_UNVERIFIED")
    group = cgroup_path(_host_file(Path(f"/proc/{pid}/cgroup")), identity)
    limits = _host_limits(group)
    _require(not any(memory_events(_host_file(group / "memory.events.local")).values()),
             "MEMORY_BASELINE_ALREADY_PRESSURED")
    gate = time.time_ns()
    _command([*docker, "container", "kill", "--signal", "SIGUSR1", identity])
    exit_code = _command([*docker, "container", "wait", identity], timeout=8).strip()
    state = _inspect(docker, identity)["State"]
    _require(exit_code == b"137" and state["ExitCode"] == 137 and state["OOMKilled"] is True
             and state["Running"] is False and _log(docker, identity, b"EOS_MEMORY_DIRECT_PRESSURE"),
             "MEMORY_CONTAINER_OOM_UNVERIFIED")
    events = _wait_for(lambda: _event_times(docker, identity, start), "MEMORY_DAEMON_DIRECT_OOM_UNOBSERVED")
    _require(len(events) == 1 and events[0] >= gate, "MEMORY_DAEMON_DIRECT_COUNT_MISMATCH")
    _wait_for(lambda: _identity(pid) != previous, "MEMORY_PROCESSES_STILL_OBSERVED")
    return {"direct_host_limits": limits, "direct_container_oom_events": len(events),
            "container_exit": state["ExitCode"], "container_oom_killed": state["OOMKilled"],
            "original_processes_absent": True}


def _observe_trial(docker, stage, image_id, mode, observer):
    name = "eos-memory-" + uuid.uuid4().hex
    try:
        identity = _command([*docker, "container", "create", "--name", name, *_OPTIONS,
                             "--mount", f"type=bind,source={stage},target=/fixture,readonly",
                             _IMAGE, "python", "-IB", _MOUNTED_WORKER, *mode], timeout=60).decode().strip()
        _profile(docker, identity, stage, image_id)
        return observer(docker, identity)
    finally:
        _command([*docker, "container", "rm", "-f", name], allow_failure=True)
        lingering = _command([*docker, "container", "ls", "-aq", "--filter", f"name=^/?{name}$"])
        _require(not lingering.strip(), "MEMORY_CONTAINER_CLEANUP_FAILED")


def observe():
    client = shutil.which("docker")
    _require(client is not None, "DOCKER_CLIENT_UNAVAILABLE")
    docker = [client, "--host", "unix:///var/run/docker.sock"]
    revision = _command(["git", "-C", _ROOT, "rev-parse", "HEAD"]).decode().strip()
    driver = _command([*docker, "info", "--format", "{{.CgroupDriver}}/{{.CgroupVersion}}"]).decode().strip()
    report = {"scope": "bounded unprivileged memory termination fixture", "host_cgroup": driver,
              "revision": revision, "release_authorized": False}
    if driver not in ("systemd/2", "cgroupfs/2"):
        return {**report, "status": "UNQUALIFIED_HOST_OBSERVER", "workload_started": False}
    image_id = _command([*docker, "image", "inspect", "--format", "{{.Id}}", _IMAGE]).decode().strip()
    with tempfile.TemporaryDirectory(prefix="eos-memory-input-") as directory:
        stage = Path(directory).resolve()
        stage.chmod(0o755)
        item = stage / _WORKER.name
        item.write_bytes(_WORKER.read_bytes())
        item.chmod(0o644)
        child = _observe_trial(docker, stage, image_id, (), _observe_child_pressure)
        direct = _observe_trial(docker, stage, image_id, ("direct",), _observe_direct_pressure)
    return {**report, **child, **direct, "daemon_oom_events": 2,
            "status": "FIXTURE_MEMORY_TERMINATION_OBSERVED",
            "workload_started": True, "container_removed": True}


if __name__ == "__main__":
    try:
        result = observe()
    except ObservationBlocked as exc:
        print(json.dumps({"status": "BLOCKED", "reason": str(exc), "release_authorized": False},
                         sort_keys=True))
        sys.exit(1)
    print(json.dumps(result, sort_keys=True))
    sys.exit(0 if result["status"] == "FIXTURE_MEMORY_TERMINATION_OBSERVED" else 2)
