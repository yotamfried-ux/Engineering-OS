"""Exercise migrations and synchronized concurrent writes on a fixture database."""

import json
from pathlib import Path
import re
import subprocess
import sys
import time


_ROOT = Path(__file__).resolve().parent
_LABEL = "org.eos.verification.fixture"
_DOCKER = ("docker", "--host", "unix:///var/run/docker.sock")
_INVARIANT = """
UPDATE verification_fixture.bookings SET seats = seats - 3
WHERE booking_id = 102 AND seats >= 4 RETURNING seats;
"""
_FORWARD_QUERY = """
SELECT json_build_object(
    'column_type', (SELECT data_type FROM information_schema.columns
      WHERE table_schema = 'verification_fixture' AND table_name = 'bookings'
      AND column_name = 'client_note'),
    'old_insert', (SELECT json_build_array(seats, client_note) FROM verification_fixture.bookings
      WHERE tenant = 'fixture_tenant_a' AND booking_id = 105),
    'new_note', (SELECT client_note FROM verification_fixture.bookings
      WHERE tenant = 'fixture_tenant_a' AND booking_id = 102)
);
"""
_BACKWARD_QUERY = """
SELECT json_build_object(
    'column_count', (SELECT count(*) FROM information_schema.columns
      WHERE table_schema = 'verification_fixture' AND table_name = 'bookings'
      AND column_name = 'client_note'),
    'old_update', (SELECT seats FROM verification_fixture.bookings
      WHERE tenant = 'fixture_tenant_a' AND booking_id = 105)
);
"""
_A_READY = """
SELECT EXISTS (SELECT FROM pg_stat_activity WHERE application_name = 'eos-fixture-a'
  AND state = 'idle in transaction' AND query LIKE 'UPDATE verification_fixture.bookings%');
"""
_B_WAITING = """
SELECT EXISTS (
    SELECT FROM pg_stat_activity AS b JOIN pg_stat_activity AS a
      ON a.pid = ANY(pg_blocking_pids(b.pid))
    WHERE b.application_name = 'eos-fixture-b' AND a.application_name = 'eos-fixture-a'
      AND b.wait_event_type = 'Lock'
);
"""
_FINAL_QUERY = """
SELECT json_build_object(
    'rows', (SELECT json_agg(json_build_array(tenant, booking_id, seats) ORDER BY tenant, booking_id)
      FROM verification_fixture.bookings),
    'rls_forced', (SELECT relforcerowsecurity FROM pg_class
      WHERE oid = 'verification_fixture.bookings'::regclass)
);
"""


def _require(condition, reason):
    if not condition:
        raise ValueError(reason)


def _read(psql, query):
    result = subprocess.run(psql, input=query, stdout=subprocess.PIPE, text=True,
                            check=True, timeout=5)
    return result.stdout.strip()


def _observe_bool(psql, query, reason):
    until = time.monotonic() + 4
    while _read(psql, query) != "t":
        if time.monotonic() >= until:
            raise ValueError(reason)
        time.sleep(0.05)


def _finish(process):
    process.stdin.close()
    process.stdin = None
    stdout, _ = process.communicate(timeout=5)
    _require(process.returncode == 0, "TRANSACTION_PROCESS_FAILED")
    return stdout.strip()


def _stop(process):
    if process is not None and process.poll() is None:
        process.kill()
        process.wait(timeout=3)


def concurrent_update(psql):
    a = b = None
    begin = (
        "SET statement_timeout = '6s'; SET idle_in_transaction_session_timeout = '12s';"
        "BEGIN; SET LOCAL ROLE fixture_tenant_a;\n"
    )
    try:
        a = subprocess.Popen(psql, stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
        a.stdin.write("SET application_name = 'eos-fixture-a';\n" + begin + _INVARIANT)
        a.stdin.flush()
        _observe_bool(psql, _A_READY, "WINNER_TRANSACTION_UNOBSERVED")
        b = subprocess.Popen(psql, stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
        b.stdin.write("SET application_name = 'eos-fixture-b';\n" + begin + _INVARIANT + "COMMIT;\n")
        b.stdin.flush()
        _observe_bool(psql, _B_WAITING, "CONTENTION_UNOBSERVED")
        a.stdin.write("COMMIT;\n")
        first = _finish(a)
        second = _finish(b)
        _require(first == "1" and second == "", "CONCURRENT_DECREMENT_MISMATCH")
    finally:
        _stop(b)
        _stop(a)
    return {"blocker_wait_observed": True, "winning_remaining_seats": 1, "second_update_rows": 0}


def require_fixture_container(name):
    _require(re.fullmatch(r"eos-pg-fixture-[a-f0-9]{32}", name), "INVALID_FIXTURE_CONTAINER")
    observed = subprocess.check_output([
        *_DOCKER, "container", "inspect", "--format",
        '{{index .Config.Labels "' + _LABEL + '"}} {{.HostConfig.NetworkMode}} {{.HostConfig.ReadonlyRootfs}}',
        name,
    ], text=True, timeout=5)
    _require(observed.strip() == "postgres none true", "UNQUALIFIED_FIXTURE_CONTAINER")


def admin_psql(name):
    return [*_DOCKER, "exec", "-i", name, "psql", "-X", "-A", "-t", "-q", "-v", "ON_ERROR_STOP=1",
            "-h", "/var/run/postgresql", "-U", "postgres", "-d", "postgres", "-f", "-"]


def run(name):
    require_fixture_container(name)
    psql = admin_psql(name)
    _read(psql, (_ROOT / "migration_up.sql").read_text())
    forward = json.loads(_read(psql, _FORWARD_QUERY))
    _require(forward == {"column_type": "text", "old_insert": [1, None], "new_note": "fixture-v2"},
             "FORWARD_MIGRATION_MISMATCH")
    _read(psql, (_ROOT / "migration_down.sql").read_text())
    rollback = json.loads(_read(psql, _BACKWARD_QUERY))
    _require(rollback == {"column_count": 0, "old_update": 2}, "ROLLBACK_MIGRATION_MISMATCH")
    transaction = concurrent_update(psql)
    backend = json.loads(_read(psql, _FINAL_QUERY))
    _require(backend == {"rows": [["fixture_tenant_a", 101, 2], ["fixture_tenant_a", 102, 1],
                                   ["fixture_tenant_a", 105, 2], ["fixture_tenant_b", 201, 3]],
                         "rls_forced": True}, "LIFECYCLE_BACKEND_MISMATCH")
    return {"status": "FIXTURE_LIFECYCLE_OBSERVED", "migration_forward": forward,
            "migration_rollback": rollback, "contention": transaction,
            "backend": backend, "release_authorized": False}


if __name__ == "__main__":
    print(json.dumps(run(sys.argv[1]), sort_keys=True))
