"""Drive tenant-scoped HTTP cancellation against one fixed Docker process tree."""

from concurrent.futures import ThreadPoolExecutor
from contextlib import closing, contextmanager
import hashlib
from http.client import HTTPConnection
import json
from pathlib import Path
import secrets
import shutil
from socketserver import ThreadingMixIn
import sqlite3
import sys
import tempfile
from threading import Event, Thread
import uuid
from wsgiref.simple_server import WSGIServer, make_server

from descendant_observation import _still_observed, snapshot_tree, start_tree, terminate_tree
from isolated_fixture import ObservationBlocked, _ROOT, _command
from job_cancellation import CancellationUnverified, JobStore, cancellation_api
from research_server import _QuietHandler


class _ThreadedServer(ThreadingMixIn, WSGIServer):
    pass


@contextmanager
def _serve(app):
    with make_server("127.0.0.1", 0, app, server_class=_ThreadedServer, handler_class=_QuietHandler) as server:
        worker = Thread(target=server.serve_forever)
        worker.start()
        try:
            yield server.server_port
        finally:
            server.shutdown()
            worker.join()


def _request(port, token, path, method="GET", body=None):
    headers = {} if token is None else {"Authorization": f"Bearer {token}"}
    with closing(HTTPConnection("127.0.0.1", port, timeout=8)) as connection:
        connection.request(method, f"/v1/jobs/{path}", body=body, headers=headers)
        response = connection.getresponse()
        return response.status, json.loads(response.read())


def _require(condition, reason):
    if not condition:
        raise ObservationBlocked(reason)


def _check(checks, label, observed, status, *, state=None, error=None):
    _require(observed[0] == status, f"CANCEL_HTTP_STATUS_MISMATCH {label}")
    if error is not None:
        _require(observed[1] == {"error": error}, f"CANCEL_HTTP_ERROR_MISMATCH {label}")
    else:
        _require(observed[1].get("state") == state and observed[1].get("release_authorized") is False,
                 f"CANCEL_HTTP_STATE_MISMATCH {label}")
    checks[label] = {"status": status, "outcome": state or error}


def _exercise(database, docker, container, identities):
    store = JobStore(database)
    for job in ("running", "blocked", "finished"):
        store.register_running("owner", job)
    _require(store.mark_completed("owner", "finished"), "CANCEL_COMPLETION_SETUP_FAILED")
    owner, other = (secrets.token_hex(24) for _ in range(2))
    credentials = {hashlib.sha256(token.encode()).hexdigest(): tenant
                   for token, tenant in ((owner, "owner"), (other, "other"))}
    entered, continue_teardown = Event(), Event()
    calls = []
    observations = {}

    def teardown(tenant, job):
        calls.append((tenant, job))
        if (tenant, job) == ("owner", "blocked"):
            raise CancellationUnverified("Fixture control with missing teardown evidence")
        if (tenant, job) != ("owner", "running"):
            raise CancellationUnverified("Unregistered fixture resource")
        entered.set()
        if not continue_teardown.wait(timeout=5):
            raise CancellationUnverified("Fixture gate expired")
        try:
            observations.update(terminate_tree(docker, container, identities))
        except ObservationBlocked as exc:
            raise CancellationUnverified(str(exc)) from None
        return True

    checks = {}
    with _serve(cancellation_api(store, credentials, teardown)) as port:
        _check(checks, "missing_credentials", _request(port, None, "running/cancel", "POST"), 401,
               error="UNAUTHORIZED")
        _check(checks, "wrong_credentials", _request(port, "a" * 48, "running/cancel", "POST"), 401,
               error="UNAUTHORIZED")
        _check(checks, "cross_tenant_cancel", _request(port, other, "running/cancel", "POST"), 404,
               error="NOT_FOUND")
        _check(checks, "cross_tenant_read", _request(port, other, "running"), 404, error="NOT_FOUND")
        _check(checks, "unknown_job", _request(port, owner, "unknown/cancel", "POST"), 404, error="NOT_FOUND")
        _check(checks, "unexpected_body", _request(port, owner, "running/cancel", "POST", b"{}"), 400,
               error="INVALID_REQUEST")
        _check(checks, "unexpected_query", _request(port, owner, "running/cancel?job=other", "POST"), 400,
               error="INVALID_REQUEST")
        _check(checks, "wrong_method", _request(port, owner, "running/cancel"), 405,
               error="METHOD_NOT_ALLOWED")
        _check(checks, "finished_job_preserved", _request(port, owner, "finished/cancel", "POST"), 409,
               state="COMPLETED")
        _check(checks, "owner_sees_running", _request(port, owner, "running"), 200, state="RUNNING")
        _require(not calls and _still_observed(identities) == identities.keys(),
                 "CANCEL_DENIED_REQUEST_CHANGED_WORKLOAD")

        with ThreadPoolExecutor(max_workers=1) as callers:
            first = callers.submit(_request, port, owner, "running/cancel", "POST")
            try:
                _require(entered.wait(timeout=3), "CANCEL_TEARDOWN_NOT_ENTERED")
                _check(checks, "concurrent_cancel", _request(port, owner, "running/cancel", "POST"), 202,
                       state="CANCELLING")
                _check(checks, "status_during_teardown", _request(port, owner, "running"), 200,
                       state="CANCELLING")
                _require(not store.mark_completed("owner", "running"), "COMPLETION_OVERWROTE_CANCELLATION")
            finally:
                continue_teardown.set()
            _check(checks, "first_cancel", first.result(), 200, state="CANCELLED")

        _check(checks, "repeated_cancel", _request(port, owner, "running/cancel", "POST"), 200,
               state="CANCELLED")
        _check(checks, "unverified_teardown", _request(port, owner, "blocked/cancel", "POST"), 503,
               state="CANCEL_BLOCKED")
        _check(checks, "blocked_retry", _request(port, owner, "blocked/cancel", "POST"), 503,
               state="CANCEL_BLOCKED")

    with _serve(cancellation_api(JobStore(database), credentials, teardown)) as port:
        _check(checks, "reopened_cancel", _request(port, owner, "running/cancel", "POST"), 200,
               state="CANCELLED")
        _check(checks, "reopened_blocked_status", _request(port, owner, "blocked"), 200,
               state="CANCEL_BLOCKED")
    _require(calls == [("owner", "running"), ("owner", "blocked")], "CANCEL_TEARDOWN_CALLED_MORE_THAN_ONCE")
    with closing(sqlite3.connect(database)) as connection:
        rows = connection.execute("SELECT tenant, job_id, state FROM research_jobs ORDER BY tenant, job_id").fetchall()
    _require(rows == [("owner", "blocked", "CANCEL_BLOCKED"), ("owner", "finished", "COMPLETED"),
                      ("owner", "running", "CANCELLED")], "CANCEL_DURABLE_STATE_MISMATCH")
    return {"http_checks": checks, "native_teardown_invocations": 1,
            "unverified_teardown_controls": 1, "database_states": rows, "observer": observations}


def observe():
    client = shutil.which("docker")
    _require(client is not None, "DOCKER_CLIENT_UNAVAILABLE")
    docker = [client, "--host", "unix:///var/run/docker.sock"]
    driver = _command([*docker, "info", "--format", "{{.CgroupDriver}}/{{.CgroupVersion}}"]).decode().strip()
    report = {"scope": "authenticated loopback cancellation of one fixed Docker fixture", "host_cgroup": driver,
              "revision": _command(["git", "-C", _ROOT, "rev-parse", "HEAD"]).decode().strip(),
              "release_authorized": False}
    if driver not in ("systemd/2", "cgroupfs/2"):
        return {**report, "status": "UNQUALIFIED_HOST_OBSERVER", "workload_started": False}

    container = "eos-cancel-" + uuid.uuid4().hex
    with tempfile.TemporaryDirectory(prefix="eos-cancel-") as directory:
        private = Path(directory)
        stage = private / "worker"
        stage.mkdir(mode=0o755)
        # Docker needs traversal to the read-only worker mount. The database remains private.
        private.chmod(0o711)
        durable = private / "state"
        durable.mkdir(mode=0o700)
        try:
            started = start_tree(docker, container, stage)
            identities = snapshot_tree(docker, container, started + 5)
            details = _exercise(durable / "state.sqlite", docker, container, identities)
        finally:
            _command([*docker, "container", "rm", "-f", container], allow_failure=True)
            lingering = _command([*docker, "container", "ls", "-aq", "--filter", f"name=^/?{container}$"])
            _require(not lingering.strip(), "CANCEL_CONTAINER_CLEANUP_FAILED")
    return {**report, **details, "workload_started": True, "status": "FIXTURE_AUTHENTICATED_CANCELLATION_OBSERVED"}


if __name__ == "__main__":
    try:
        result = observe()
    except ObservationBlocked as exc:
        print(json.dumps({"status": "BLOCKED", "reason": str(exc), "release_authorized": False},
                         sort_keys=True))
        sys.exit(1)
    print(json.dumps(result, sort_keys=True))
    sys.exit(0 if result["status"] == "FIXTURE_AUTHENTICATED_CANCELLATION_OBSERVED" else 2)
