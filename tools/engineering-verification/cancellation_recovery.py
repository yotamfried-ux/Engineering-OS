"""Single-host recovery for fixed cancellation experiments with an owned journal."""

from contextlib import closing, contextmanager
from dataclasses import dataclass
import fcntl
import hashlib
import json
from pathlib import Path
import re
import sqlite3
import time

from descendant_observation import _still_observed, snapshot_tree, terminate_tree
from isolated_fixture import ObservationBlocked, _command
from job_cancellation import JobStore


_ROLES = ("init", "parent", "child", "grandchild")
_BOOT_PATH = Path("/proc/sys/kernel/random/boot_id")
_SCHEMA = """
CREATE TABLE cancellation_binding (
    tenant TEXT NOT NULL,
    job TEXT NOT NULL,
    workload TEXT NOT NULL,
    witness TEXT,
    PRIMARY KEY (tenant, job)
)
"""


class CoordinatorBusy(RuntimeError):
    """Another coordinator on this host holds the workspace lease."""


def _require(condition, reason):
    if not condition:
        raise ObservationBlocked(reason)


def boot_identity():
    return _BOOT_PATH.read_text(encoding="ascii").strip()


def _encode(document):
    return json.dumps(document, sort_keys=True, separators=(",", ":"))


@dataclass(frozen=True)
class Binding:
    container_id: str
    container_name: str
    boot_id: str
    identities: dict[str, tuple[int, int]]

    def serialize(self):
        return _encode({"container_id": self.container_id, "container_name": self.container_name,
                        "boot_id": self.boot_id, "identities": self.identities})

    @classmethod
    def parse(cls, raw):
        try:
            value = json.loads(raw)
            _require(set(value) == {"container_id", "container_name", "boot_id", "identities"},
                     "CANCEL_RECOVERY_BINDING_INVALID")
            saved = value.pop("identities")
            _require(isinstance(saved, dict) and set(saved) == set(_ROLES),
                     "CANCEL_RECOVERY_BINDING_INVALID")
            identities = {role: tuple(saved[role]) for role in _ROLES}
            _require(all(len(pair) == 2 and all(type(item) is int and item > 0 for item in pair)
                         for pair in identities.values()), "CANCEL_RECOVERY_BINDING_INVALID")
            _require(len({pid for pid, _ in identities.values()}) == len(_ROLES),
                     "CANCEL_RECOVERY_BINDING_INVALID")
            binding = cls(**value, identities=identities)
            _require(re.fullmatch(r"[a-f0-9]{64}", binding.container_id)
                     and re.fullmatch(r"eos-cancel-recovery-[a-f0-9]{32}", binding.container_name)
                     and re.fullmatch(r"[a-f0-9-]{36}", binding.boot_id),
                     "CANCEL_RECOVERY_BINDING_INVALID")
        except (ValueError, TypeError, KeyError):
            raise ObservationBlocked("CANCEL_RECOVERY_BINDING_INVALID") from None
        return binding

    def fingerprint(self):
        return hashlib.sha256(self.serialize().encode()).hexdigest()


class RecoveryJournal:
    """Store workload identity and a fixture witness in an operator-owned database."""

    def __init__(self, directory: Path, *, create=False):
        self._path = directory / "jobs.sqlite"
        self._lock = directory / "coordinator.lock"
        self.store = JobStore(self._path)
        if create:
            with closing(self._connect()) as connection, connection:
                connection.execute(_SCHEMA)

    def _connect(self):
        return sqlite3.connect(self._path, timeout=4)

    @contextmanager
    def lease(self):
        with self._lock.open("a+b") as lock:
            try:
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                raise CoordinatorBusy from None
            yield

    def register(self, tenant, job, binding):
        raw = binding.serialize()
        Binding.parse(raw)
        # Single transaction binds the workload and enrolls it as runnable.
        with closing(self._connect()) as connection, connection:
            connection.execute("INSERT INTO research_jobs VALUES (?, ?, 'RUNNING')", (tenant, job))
            connection.execute("INSERT INTO cancellation_binding VALUES (?, ?, ?, NULL)", (tenant, job, raw))

    def read(self, tenant, job):
        with closing(self._connect()) as connection:
            row = connection.execute(
                "SELECT workload, witness FROM cancellation_binding WHERE tenant = ? AND job = ?", (tenant, job)
            ).fetchone()
        _require(row is not None, "CANCEL_RECOVERY_BINDING_MISSING")
        return Binding.parse(row[0]), row[1]

    def record(self, tenant, job, binding, observed):
        witness = _expected_witness(binding)
        _require(observed == witness["observation"], "CANCEL_RECOVERY_WITNESS_INVALID")
        with closing(self._connect()) as connection, connection:
            result = connection.execute(
                "UPDATE cancellation_binding SET witness = ? "
                "WHERE tenant = ? AND job = ? AND workload = ? AND witness IS NULL",
                (_encode(witness), tenant, job, binding.serialize()),
            )
            _require(result.rowcount == 1, "CANCEL_RECOVERY_WITNESS_CONFLICT")


def _expected_witness(binding):
    return {"workload_sha256": binding.fingerprint(),
            "observation": {"roles_observed_before_stop": list(_ROLES),
                            "verified_absent_after_stop": list(_ROLES),
                            "signal_requested": "SIGKILL", "exit_code": 137, "container_removed": True}}


def _matching_container(docker, binding):
    _require(binding.boot_id == boot_identity(), "CANCEL_RECOVERY_HOST_CHANGED")
    ids = _command([*docker, "container", "ls", "-aq", "--no-trunc",
                    "--filter", f"name=^/?{binding.container_name}$"]).decode().split()
    _require(not ids or ids == [binding.container_id], "CANCEL_RECOVERY_CONTAINER_ID_MISMATCH")
    return bool(ids)


def observe_teardown(docker, binding):
    _require(_matching_container(docker, binding), "CANCEL_RECOVERY_CONTAINER_ABSENT")
    observed = snapshot_tree(docker, binding.container_id, time.monotonic() + 3)
    _require(observed == binding.identities, "CANCEL_RECOVERY_PROCESS_ID_MISMATCH")
    return terminate_tree(docker, binding.container_name, observed, container_id=binding.container_id)


def reconcile(journal, docker, tenant, job):
    """Resolve an interrupted claim only with the exact workload or an existing witness."""
    with journal.lease():
        state = journal.store.get(tenant, job)
        if state != "CANCELLING":
            return {"state": state, "action": "NO_TRANSITION"}
        try:
            binding, witness = journal.read(tenant, job)
            if _matching_container(docker, binding):
                _require(witness is None, "CANCEL_RECOVERY_LIVE_WITH_WITNESS")
                observed = observe_teardown(docker, binding)
                journal.record(tenant, job, binding, observed)
                action = "VERIFIED_LIVE_TEARDOWN"
            else:
                _require(witness == _encode(_expected_witness(binding)) and not _still_observed(binding.identities),
                         "CANCEL_RECOVERY_ABSENCE_UNVERIFIED")
                action = "VERIFIED_EXISTING_WITNESS"
        except ObservationBlocked as exc:
            return {"state": journal.store.resolve_cancellation(tenant, job, observed=False),
                    "action": "BLOCKED", "reason": str(exc)}
        return {"state": journal.store.resolve_cancellation(tenant, job, observed=True), "action": action}
