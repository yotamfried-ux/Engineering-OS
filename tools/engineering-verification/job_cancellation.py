"""Tenant-scoped research cancellation with a trusted teardown callback."""

from collections.abc import Callable, Mapping
from contextlib import closing
from http import HTTPStatus
from pathlib import Path
import re
import sqlite3

from research_api import _authenticated_tenant, _configured_credentials, _reply


_ROUTE = re.compile(r"/v1/jobs/([A-Za-z0-9][A-Za-z0-9_.-]{0,127})(/cancel)?")
_SCHEMA = """
CREATE TABLE IF NOT EXISTS research_jobs (
    tenant TEXT NOT NULL,
    job_id TEXT NOT NULL,
    state TEXT NOT NULL CHECK (state IN ('RUNNING', 'COMPLETED', 'CANCELLING', 'CANCELLED', 'CANCEL_BLOCKED')),
    PRIMARY KEY (tenant, job_id)
)
"""
_LOOKUP = "SELECT state FROM research_jobs WHERE tenant = ? AND job_id = ?"


class CancellationUnverified(RuntimeError):
    """The trusted callback could not establish teardown."""


class JobStore:
    """Store lifecycle state in a trusted, protected SQLite location."""

    def __init__(self, path: Path):
        self._path = path
        with closing(self._connect()) as connection, connection:
            connection.execute(_SCHEMA)

    def _connect(self):
        return sqlite3.connect(self._path, timeout=4)

    def register_running(self, tenant: str, job: str) -> None:
        """Register a job observed by the trusted caller before accepting client requests."""
        with closing(self._connect()) as connection, connection:
            connection.execute("INSERT INTO research_jobs VALUES (?, ?, 'RUNNING')", (tenant, job))

    def get(self, tenant: str, job: str) -> str | None:
        with closing(self._connect()) as connection:
            row = connection.execute(_LOOKUP, (tenant, job)).fetchone()
        return row[0] if row else None

    def mark_completed(self, tenant: str, job: str) -> bool:
        with closing(self._connect()) as connection, connection:
            result = connection.execute(
                "UPDATE research_jobs SET state = 'COMPLETED' WHERE tenant = ? AND job_id = ? AND state = 'RUNNING'",
                (tenant, job),
            )
            return result.rowcount == 1

    def claim_cancellation(self, tenant: str, job: str) -> tuple[str | None, bool]:
        with closing(self._connect()) as connection, connection:
            connection.execute("BEGIN IMMEDIATE")
            row = connection.execute(_LOOKUP, (tenant, job)).fetchone()
            if row is None or row[0] != "RUNNING":
                return (row[0] if row else None), False
            connection.execute("UPDATE research_jobs SET state = 'CANCELLING' WHERE tenant = ? AND job_id = ?",
                               (tenant, job))
            return "CANCELLING", True

    def resolve_cancellation(self, tenant: str, job: str, *, observed: bool) -> str:
        state = "CANCELLED" if observed is True else "CANCEL_BLOCKED"
        with closing(self._connect()) as connection, connection:
            result = connection.execute(
                "UPDATE research_jobs SET state = ? WHERE tenant = ? AND job_id = ? AND state = 'CANCELLING'",
                (state, tenant, job),
            )
            if result.rowcount != 1:
                raise sqlite3.IntegrityError("CANCELLATION_TRANSITION_LOST")
        return state


def cancellation_api(store: JobStore, tenants: Mapping[str, str],
                     teardown: Callable[[str, str], bool]) -> Callable:
    """Serve status and cancellation for trusted registered jobs, with no dispatch operation."""
    credentials = _configured_credentials(tenants)
    if any(not isinstance(tenant, str) or not tenant for _, tenant in credentials):
        raise ValueError("Invalid tenant identity")

    def application(environ, start_response):
        tenant = _authenticated_tenant(environ, credentials)
        if tenant is None:
            return _reply(start_response, HTTPStatus.UNAUTHORIZED, {"error": "UNAUTHORIZED"},
                          (("WWW-Authenticate", "Bearer"),))
        route = _ROUTE.fullmatch(environ.get("PATH_INFO", ""))
        if route is None:
            return _reply(start_response, HTTPStatus.NOT_FOUND, {"error": "NOT_FOUND"})
        job, cancelling = route.groups()
        method = "POST" if cancelling else "GET"
        if environ.get("REQUEST_METHOD") != method:
            return _reply(start_response, HTTPStatus.METHOD_NOT_ALLOWED, {"error": "METHOD_NOT_ALLOWED"},
                          (("Allow", method),))
        if (environ.get("QUERY_STRING") or environ.get("HTTP_TRANSFER_ENCODING")
                or environ.get("CONTENT_LENGTH") not in (None, "", "0")):
            return _reply(start_response, HTTPStatus.BAD_REQUEST, {"error": "INVALID_REQUEST"})
        try:
            if cancelling:
                state, claimed = store.claim_cancellation(tenant, job)
                if claimed:
                    try:
                        verified = teardown(tenant, job)
                    except CancellationUnverified:
                        verified = False
                    state = store.resolve_cancellation(tenant, job, observed=verified)
            else:
                state = store.get(tenant, job)
        except sqlite3.Error:
            return _reply(start_response, HTTPStatus.SERVICE_UNAVAILABLE, {"error": "JOB_STORE_UNAVAILABLE"})
        if state is None:
            return _reply(start_response, HTTPStatus.NOT_FOUND, {"error": "NOT_FOUND"})
        status = HTTPStatus.OK
        if cancelling:
            status = {"CANCELLING": HTTPStatus.ACCEPTED, "COMPLETED": HTTPStatus.CONFLICT,
                      "CANCEL_BLOCKED": HTTPStatus.SERVICE_UNAVAILABLE}.get(state, HTTPStatus.OK)
        return _reply(start_response, status, {"job_id": job, "state": state,
                                              "release_authorized": False})
    return application
