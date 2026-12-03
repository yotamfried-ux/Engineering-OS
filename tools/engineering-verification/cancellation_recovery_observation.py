"""Kill a fixed cancellation coordinator at controlled points and restart it."""

from dataclasses import replace
import json
from pathlib import Path
import selectors
import shutil
import signal
import subprocess
import sys
import tempfile
import uuid

from cancellation_recovery import (Binding, CoordinatorBusy, RecoveryJournal, boot_identity,
                                   observe_teardown, reconcile)
from descendant_observation import _still_observed, snapshot_tree, start_tree
from isolated_fixture import ObservationBlocked, _ROOT, _command


_PHASES = {
    "before_stop": {"state": "CANCELLED", "action": "VERIFIED_LIVE_TEARDOWN"},
    "after_witness": {"state": "CANCELLED", "action": "VERIFIED_EXISTING_WITNESS"},
    "before_witness": {"state": "CANCEL_BLOCKED", "action": "BLOCKED",
                       "reason": "CANCEL_RECOVERY_ABSENCE_UNVERIFIED"},
}
_TENANT = "fixture-owner"
_READY = b"EOS_PENDING_BEFORE_RESTART\n"


def _require(condition, reason):
    if not condition:
        raise ObservationBlocked(reason)


def _docker():
    client = shutil.which("docker")
    _require(client is not None, "DOCKER_CLIENT_UNAVAILABLE")
    return [client, "--host", "unix:///var/run/docker.sock"]


def _interruptible_worker(docker, journal, phase):
    with journal.lease():
        claimed = journal.store.claim_cancellation(_TENANT, phase)
        _require(claimed == ("CANCELLING", True), "CANCEL_RECOVERY_CLAIM_FAILED")
        if phase != "before_stop":
            binding, witness = journal.read(_TENANT, phase)
            _require(witness is None, "CANCEL_RECOVERY_UNEXPECTED_WITNESS")
            observed = observe_teardown(docker, binding)
            if phase == "after_witness":
                journal.record(_TENANT, phase, binding, observed)
        sys.stdout.buffer.write(_READY)
        sys.stdout.buffer.flush()
        sys.stdin.buffer.read(1)
        raise ObservationBlocked("CANCEL_RECOVERY_CONTROL_NOT_INTERRUPTED")


def _worker_command(mode, directory, phase):
    return [sys.executable, "-IB", str(Path(__file__).resolve()), mode, str(directory), phase]


def _invoke_recovery(directory, phase):
    result = subprocess.run(_worker_command("recover", directory, phase), stdin=subprocess.DEVNULL,
                            capture_output=True, text=True, timeout=13)
    _require(result.returncode == 0 or result.returncode == 3, "CANCEL_RECOVERY_FRESH_PROCESS_FAILED")
    return result.returncode, json.loads(result.stdout)


def _interrupt(directory, phase, journal, binding):
    worker = subprocess.Popen(_worker_command("owner", directory, phase), stdin=subprocess.PIPE,
                              stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    try:
        with selectors.DefaultSelector() as selector:
            selector.register(worker.stdout, selectors.EVENT_READ)
            _require(selector.select(9) and worker.stdout.readline(128) == _READY,
                     "CANCEL_RECOVERY_CHECKPOINT_UNOBSERVED")
        state = journal.store.get(_TENANT, phase)
        _require(state == "CANCELLING", "CANCEL_RECOVERY_PENDING_STATE_UNOBSERVED")
        saved, witness = journal.read(_TENANT, phase)
        _require(saved == binding and (witness is not None) == (phase == "after_witness"),
                 "CANCEL_RECOVERY_EXPECTED_WITNESS_MISMATCH")
        if phase == "before_stop":
            competing = _invoke_recovery(directory, phase)
            _require(competing == (3, {"action": "LEASE_HELD"}) and journal.store.get(_TENANT, phase) == state,
                     "CANCEL_RECOVERY_LIVE_COORDINATOR_NOT_PROTECTED")
        worker.kill()
        _require(worker.wait(timeout=3) == -signal.SIGKILL, "CANCEL_RECOVERY_COORDINATOR_KILL_UNVERIFIED")
    finally:
        if worker.poll() is None:
            worker.kill()
            worker.wait(timeout=3)
        worker.stdin.close()
        worker.stdout.close()


def _reject_wrong_binding(docker, binding):
    identity = "0" * 64 if binding.container_id != "0" * 64 else "1" * 64
    altered_id = replace(binding, container_id=identity)
    original = binding.identities["child"]
    altered_process = replace(binding, identities={**binding.identities, "child": (original[0], original[1] + 1)})
    rejected = []
    for altered, reason in ((altered_id, "CANCEL_RECOVERY_CONTAINER_ID_MISMATCH"),
                            (altered_process, "CANCEL_RECOVERY_PROCESS_ID_MISMATCH")):
        try:
            observe_teardown(docker, altered)
        except ObservationBlocked as exc:
            _require(str(exc) == reason, "CANCEL_RECOVERY_WRONG_ID_TEST_MISMATCH")
            rejected.append(reason)
        else:
            raise ObservationBlocked("CANCEL_RECOVERY_WRONG_ID_NOT_REJECTED")
    _require(_still_observed(binding.identities) == binding.identities.keys(),
             "CANCEL_RECOVERY_WRONG_ID_CHANGED_WORKLOAD")
    return rejected


def _trial(docker, phase):
    name = "eos-cancel-recovery-" + uuid.uuid4().hex
    with tempfile.TemporaryDirectory(prefix="eos-cancel-recovery-") as location:
        base = Path(location)
        base.chmod(0o711)
        private = base / "state"
        private.mkdir(mode=0o700)
        stage = base / "worker"
        stage.mkdir(mode=0o755)
        trial = RecoveryJournal(private, create=True)
        try:
            started = start_tree(docker, name, stage)
            identities = snapshot_tree(docker, name, started + 5)
            identifier = _command([*docker, "container", "inspect", "--format", "{{.Id}}", name]).decode().strip()
            binding = Binding(identifier, name, boot_identity(), identities)
            trial.register(_TENANT, phase, binding)
            wrong_identity = _reject_wrong_binding(docker, binding) if phase == "before_stop" else []
            _interrupt(private, phase, trial, binding)

            before_restart = _still_observed(identities)
            _require(before_restart == (identities.keys() if phase == "before_stop" else set()),
                     "CANCEL_RECOVERY_WRONG_INTERRUPTION_POINT")
            observed = _invoke_recovery(private, phase)
            _require(observed == (0, _PHASES[phase]), "CANCEL_RECOVERY_RESULT_MISMATCH")
            state = trial.store.get(_TENANT, phase)
            _require(state == observed[1]["state"], "CANCEL_RECOVERY_DURABLE_STATE_MISMATCH")
            repeat = _invoke_recovery(private, phase)
            _require(repeat == (0, {"state": state, "action": "NO_TRANSITION"}),
                     "CANCEL_RECOVERY_REPEAT_CHANGED_OUTCOME")
            _require(not _still_observed(identities), "CANCEL_RECOVERY_PROCESSES_REMAIN")
            result = {**observed[1], "coordinator_exit_signal": "SIGKILL",
                      "prior_durable_state": "CANCELLING", "original_processes_absent_after": list(identities),
                      "live_original_processes_before_recovery": len(before_restart),
                      "repeat_action": repeat[1]["action"], "container_removed": True}
            if wrong_identity:
                result["wrong_identity_controls"] = wrong_identity
                result["active_lease_rejected_competing_recovery"] = True
            return result
        finally:
            _command([*docker, "container", "rm", "-f", name], allow_failure=True)
            remaining = _command([*docker, "container", "ls", "-aq", "--filter", f"name=^/?{name}$"])
            _require(not remaining.strip(), "CANCEL_RECOVERY_CONTAINER_CLEANUP_FAILED")


def observe():
    docker = _docker()
    driver = _command([*docker, "info", "--format", "{{.CgroupDriver}}/{{.CgroupVersion}}"]).decode().strip()
    report = {"scope": "fixed same-host cancellation recovery with an exclusive coordinator",
              "host_cgroup": driver, "revision": _command(["git", "-C", _ROOT, "rev-parse", "HEAD"]).decode().strip(),
              "release_authorized": False}
    if driver not in ("systemd/2", "cgroupfs/2"):
        return {**report, "status": "UNQUALIFIED_HOST_OBSERVER", "workload_started": False}
    trials = {phase: _trial(docker, phase) for phase in _PHASES}
    return {**report, "status": "FIXTURE_INTERRUPTED_CANCELLATION_OBSERVED", "workload_started": True,
            "trials": trials}


def main():
    if len(sys.argv) == 4 and sys.argv[1] in ("owner", "recover") and sys.argv[3] in _PHASES:
        mode, directory, phase = sys.argv[1:]
        journal = RecoveryJournal(Path(directory))
        if mode == "owner":
            _interruptible_worker(_docker(), journal, phase)
        try:
            result = reconcile(journal, _docker(), _TENANT, phase)
        except CoordinatorBusy:
            print(json.dumps({"action": "LEASE_HELD"}))
            return 3
        print(json.dumps(result, sort_keys=True))
        return 0

    result = observe()
    print(json.dumps(result, sort_keys=True))
    return 0 if result["workload_started"] else 2


if __name__ == "__main__":
    try:
        sys.exit(main())
    except ObservationBlocked as exc:
        print(json.dumps({"status": "BLOCKED", "reason": str(exc), "release_authorized": False}, sort_keys=True))
        sys.exit(1)
