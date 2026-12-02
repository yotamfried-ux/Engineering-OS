"""Persist research drafts under a trusted tenant and request identity."""

from collections.abc import Collection, Mapping
from contextlib import closing
import hashlib
import json
from pathlib import Path
import re
import sqlite3

from planning import plan_from_signed_git
from policy.plan import CompiledPlan


_IDENTITY = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,127}")
_SHA256 = re.compile(r"[0-9a-f]{64}")
_MAX_PLAN_BYTES = 8 * 1024 * 1024
_SCHEMA = """
CREATE TABLE IF NOT EXISTS plans (
    tenant TEXT NOT NULL,
    request_id TEXT NOT NULL,
    sha256 TEXT NOT NULL,
    payload BLOB NOT NULL,
    PRIMARY KEY (tenant, request_id)
)
"""
_LOOKUP = "SELECT payload, sha256 FROM plans WHERE tenant = ? AND request_id = ?"


class PlanStoreBlocked(ValueError):
    """A stable denial from the research plan store."""


def _validate_identity(tenant: str, request_id: str) -> None:
    if any(not isinstance(value, str) or not _IDENTITY.fullmatch(value)
           for value in (tenant, request_id)):
        raise PlanStoreBlocked("INVALID_REQUEST_IDENTITY")


def _valid_plan(plan: CompiledPlan) -> bool:
    if (type(plan.payload) is not bytes or not 1 <= len(plan.payload) <= _MAX_PLAN_BYTES
            or plan.sha256 != hashlib.sha256(plan.payload).hexdigest()):
        return False
    try:
        data = json.loads(plan.payload.decode("utf-8"))
    except (ValueError, RecursionError):
        return False
    if type(data) is not dict:
        return False
    proof = data.get("approval_sha256")
    issuer = data.get("approval_issuer")
    return (data.get("decision") == "NO_GO"
            and data.get("execution_authorized") is False
            and data.get("release_authorized") is False
            and isinstance(proof, str) and _SHA256.fullmatch(proof) is not None
            and isinstance(issuer, str) and _IDENTITY.fullmatch(issuer) is not None)


def _stored_plan(row: tuple) -> CompiledPlan:
    plan = CompiledPlan(*row)
    if not _valid_plan(plan):
        raise PlanStoreBlocked("STORED_PLAN_INVALID")
    return plan


class PlanStore:
    """Local SQLite store for a single trusted service instance.

    The caller supplies a database path, authenticated tenant, and that
    tenant's independently controlled mirrors, policy, keyring and revocations.
    This service drafts plans only.
    """

    def __init__(self, path: Path):
        self._path = path
        try:
            with closing(self._connect()) as conn, conn:
                conn.execute(_SCHEMA)
        except sqlite3.Error as exc:
            raise PlanStoreBlocked("PLAN_STORE_UNAVAILABLE") from exc

    def _connect(self) -> sqlite3.Connection:
        return sqlite3.connect(self._path, timeout=5)

    def submit(self, tenant: str, request_id: str, mirrors: Mapping[tuple[str, str], Path],
               policy_bytes: bytes, payload: bytes, signature: bytes,
               public_keys: Mapping[str, bytes], revoked: Collection[tuple[str, str]], *,
               now: int) -> CompiledPlan:
        """Revalidate approval on every submission, then atomically record the draft."""
        _validate_identity(tenant, request_id)
        plan = plan_from_signed_git(mirrors, policy_bytes, payload, signature,
                                    public_keys, revoked, now=now)
        return self._record(tenant, request_id, plan)

    def _record(self, tenant: str, request_id: str, plan: CompiledPlan) -> CompiledPlan:
        if not _valid_plan(plan):
            raise PlanStoreBlocked("INVALID_PLAN")
        try:
            with closing(self._connect()) as conn, conn:
                conn.execute("BEGIN IMMEDIATE")
                row = conn.execute(_LOOKUP, (tenant, request_id)).fetchone()
                if row is not None:
                    stored = _stored_plan(row)
                    if stored != plan:
                        raise PlanStoreBlocked("IDEMPOTENCY_CONFLICT")
                    return stored
                conn.execute("INSERT INTO plans VALUES (?, ?, ?, ?)",
                             (tenant, request_id, plan.sha256, plan.payload))
        except sqlite3.Error as exc:
            raise PlanStoreBlocked("PLAN_STORE_UNAVAILABLE") from exc
        return plan

    def get(self, tenant: str, request_id: str) -> CompiledPlan | None:
        """Return a historical draft within the caller's authenticated tenant."""
        _validate_identity(tenant, request_id)
        try:
            with closing(self._connect()) as conn:
                row = conn.execute(_LOOKUP, (tenant, request_id)).fetchone()
        except sqlite3.Error as exc:
            raise PlanStoreBlocked("PLAN_STORE_UNAVAILABLE") from exc
        return None if row is None else _stored_plan(row)
