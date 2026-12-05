"""Verify separately witnessed, compile-only research evidence."""

from collections.abc import Collection, Mapping
from contextlib import closing
import hashlib
import json
from pathlib import Path
import re
import runpy
import sqlite3

from policy.ed25519 import SignatureBlocked, verify_signature
from processing_contract.bundle import ADAPTER_ID as MEDIA_FIXTURE, classify_fixture


_PREFIX = b"engineering-verification/runner-evidence/v1\x00"
_ID = re.compile(r"[A-Za-z0-9_.:-]{1,128}")
_SCOPED_ID = re.compile(r"[A-Za-z0-9_.:/-]{1,512}")
_REPOSITORY = re.compile(r"[A-Za-z0-9_.-]{1,128}/[A-Za-z0-9_.-]{1,128}")
_SHA1 = re.compile(r"[a-f0-9]{40}")
_SHA256 = re.compile(r"[a-f0-9]{64}")
_SHA256_FIELDS = {"policy_sha256", "plan_sha256", "environment_sha256", "tool_sha256",
                  "adapter_sha256", "source_sha256"}
_BINDING_FIELDS = _SHA256_FIELDS | {
    "tenant", "run_id", "job_id", "check_id", "attempt_id", "repository", "issuer",
    "commit_sha", "tree_sha", "adapter_id", "tool_version",
}
_FIELDS = {"schema_version", "receipt_id", "binding", "started_at", "finished_at",
           "elapsed_ms", "exit_code", "artifact_sha256"}
_ARTIFACT_FIELDS = {"adapter_id", "tool_version", "release_authorized", "executed",
                    "failed", "skipped", "line", "source_sha256", "status", "reason"}
_MAX_BYTES = 16 * 1024
_SCHEMA = """
CREATE TABLE IF NOT EXISTS consumed_runner_evidence (
    issuer TEXT NOT NULL, receipt_id TEXT NOT NULL, tenant TEXT NOT NULL,
    run_id TEXT NOT NULL, check_id TEXT NOT NULL, attempt_id TEXT NOT NULL,
    receipt_sha256 TEXT NOT NULL,
    PRIMARY KEY (issuer, receipt_id),
    UNIQUE (tenant, run_id, check_id, attempt_id)
)
"""
_RESULT_SCHEMA = """
CREATE TABLE IF NOT EXISTS verified_fixture_observations (
    receipt_sha256 TEXT PRIMARY KEY, tenant TEXT NOT NULL, run_id TEXT NOT NULL,
    plan_sha256 TEXT NOT NULL, payload BLOB NOT NULL, payload_sha256 TEXT NOT NULL
)
"""
_REQUEST_SCOPE_SCHEMA = """
CREATE TABLE IF NOT EXISTS fixture_observation_requests (
    receipt_sha256 TEXT PRIMARY KEY, request_id TEXT NOT NULL
)
"""
_REQUEST_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,127}")
_MAX_OBSERVATIONS = 256


class EvidenceBlocked(ValueError):
    """A stable, publishable reason for blocking evidence."""


class EvidenceLedger:
    """Local distinct-attempt ledger in storage owned by the evidence service."""

    def __init__(self, path: Path):
        self._path = path
        try:
            with closing(self._connect()) as conn, conn:
                conn.execute(_SCHEMA)
                conn.execute(_RESULT_SCHEMA)
                conn.execute(_REQUEST_SCOPE_SCHEMA)
                conn.execute('CREATE INDEX IF NOT EXISTS fixture_observations_scope ON verified_fixture_observations (tenant, run_id, plan_sha256)')
        except sqlite3.Error as exc:
            raise EvidenceBlocked("EVIDENCE_LEDGER_UNAVAILABLE") from exc

    def _connect(self) -> sqlite3.Connection:
        return sqlite3.connect(self._path, timeout=5)

    def consume(self, issuer: str, receipt_id: str, tenant: str, run_id: str,
                check_id: str, attempt_id: str, receipt_sha256: str, *,
                observation: dict | None = None, request_id: str | None = None) -> None:
        if request_id is not None and (not _matches(_REQUEST_ID, request_id) or observation is None):
            raise EvidenceBlocked("INVALID_OBSERVATION_REQUEST")
        try:
            with closing(self._connect()) as conn, conn:
                conn.execute("INSERT INTO consumed_runner_evidence VALUES (?,?,?,?,?,?,?)",
                             (issuer, receipt_id, tenant, run_id, check_id, attempt_id, receipt_sha256))
                if observation is not None:
                    raw = json.dumps(observation, sort_keys=True, separators=(",", ":")).encode("utf-8")
                    conn.execute("INSERT INTO verified_fixture_observations VALUES (?,?,?,?,?,?)",
                                 (receipt_sha256, tenant, run_id, observation["binding"]["plan_sha256"],
                                  raw, hashlib.sha256(raw).hexdigest()))
                    if request_id is not None:
                        conn.execute("INSERT INTO fixture_observation_requests VALUES (?,?)",
                                     (receipt_sha256, request_id))
        except sqlite3.IntegrityError as exc:
            raise EvidenceBlocked("EVIDENCE_REPLAY") from exc
        except sqlite3.Error as exc:
            raise EvidenceBlocked("EVIDENCE_LEDGER_UNAVAILABLE") from exc

    def observations(self, tenant: str, run_id: str, plan_sha256: str, *, request_id: str) -> list[dict]:
        """Read bounded historical, locally verified fixture observations.

        Storage is operator-owned; checksums detect accidental corruption,
        not a malicious database administrator. Older consumed receipts have
        no observation and cannot be reconstructed as verified results.
        Historical observations without request routing are not attributed
        to a new request. This local route is not a signed v1 receipt field.
        """
        if not _matches(_REQUEST_ID, request_id):
            raise EvidenceBlocked("INVALID_OBSERVATION_REQUEST")
        try:
            with closing(self._connect()) as conn:
                rows = conn.execute(
                    "SELECT o.payload,o.payload_sha256,o.receipt_sha256,c.issuer,c.receipt_id,"
                    "c.check_id,c.attempt_id,c.tenant,c.run_id "
                    "FROM verified_fixture_observations o JOIN fixture_observation_requests q "
                    "ON q.receipt_sha256=o.receipt_sha256 LEFT JOIN consumed_runner_evidence c "
                    "ON o.receipt_sha256=c.receipt_sha256 "
                    "WHERE o.tenant=? AND o.run_id=? AND o.plan_sha256=? AND q.request_id=? "
                    "ORDER BY o.rowid LIMIT ?",
                    (tenant, run_id, plan_sha256, request_id, _MAX_OBSERVATIONS + 1)).fetchall()
        except sqlite3.Error as exc:
            raise EvidenceBlocked("EVIDENCE_LEDGER_UNAVAILABLE") from exc
        if len(rows) > _MAX_OBSERVATIONS:
            raise EvidenceBlocked("OBSERVATION_LIMIT")
        results = []
        fields = {"binding","receipt_id","receipt_sha256","artifact_sha256","status",
                  "finished_at","exit_code","execution_authorized","release_authorized"}
        for raw, digest, receipt_hash, issuer, receipt_id, check_id, attempt_id, owner, run in rows:
            if (type(raw) is not bytes or not 1 <= len(raw) <= _MAX_BYTES
                    or hashlib.sha256(raw).hexdigest() != digest):
                raise EvidenceBlocked("STORED_OBSERVATION_INVALID")
            value = _decode(raw, fields, "STORED_OBSERVATION_INVALID")
            binding = value["binding"]
            if (not _valid_binding(binding) or binding["tenant"] != tenant
                    or binding["run_id"] != run_id or binding["plan_sha256"] != plan_sha256
                    or owner != tenant or run != run_id or binding["issuer"] != issuer
                    or binding["check_id"] != check_id or binding["attempt_id"] != attempt_id
                    or value["receipt_id"] != receipt_id or value["receipt_sha256"] != receipt_hash
                    or not _matches(_SHA256, receipt_hash)
                    or not _matches(_SHA256, value["artifact_sha256"])
                    or value["execution_authorized"] is not False or value["release_authorized"] is not False
                    or type(value["finished_at"]) is not int or type(value["exit_code"]) is not int
                    or (value["status"], value["exit_code"]) not in (("FIXTURE_PASS",0),("FIXTURE_FAIL",1))):
                raise EvidenceBlocked("STORED_OBSERVATION_INVALID")
            results.append(value)
        return results


def _matches(pattern: re.Pattern, value: object) -> bool:
    return type(value) is str and pattern.fullmatch(value) is not None


def _unique_pairs(pairs: list[tuple]) -> dict:
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError("Duplicate field")
    return result


def _decode(raw: bytes, fields: set, code: str) -> dict:
    try:
        document = json.loads(raw.decode("utf-8"), object_pairs_hook=_unique_pairs)
    except (ValueError, RecursionError) as exc:
        raise EvidenceBlocked(code) from exc
    if type(document) is not dict or document.keys() != fields:
        raise EvidenceBlocked(code)
    return document


def _valid_binding(binding: object) -> bool:
    return (type(binding) is dict and binding.keys() == _BINDING_FIELDS
            and binding["adapter_id"] in ("python-syntax", "browser-axe-db", MEDIA_FIXTURE)
            and _matches(_REPOSITORY, binding["repository"])
            and _matches(_SCOPED_ID, binding["check_id"])
            and all(_matches(_ID, binding[key]) for key in
                    ("tenant", "run_id", "job_id", "attempt_id", "issuer", "tool_version"))
            and all(_matches(_SHA1, binding[key]) for key in ("commit_sha", "tree_sha"))
            and all(_matches(_SHA256, binding[key]) for key in _SHA256_FIELDS))


def _syntax_status(artifact: bytes, binding: dict, exit_code: int) -> str:
    code = "ARTIFACT_CONTRACT"
    result = _decode(artifact, _ARTIFACT_FIELDS, code)
    if (any(result[key] != binding[key] for key in ("adapter_id", "tool_version", "source_sha256"))
            or result["release_authorized"] is not False
            or any(type(result[key]) is not int for key in ("executed", "failed", "skipped"))
            or result["executed"] != 1 or result["skipped"] != 0):
        raise EvidenceBlocked(code)
    if (exit_code == 0 and result["status"] == "PASS" and result["failed"] == 0
            and result["line"] is None and result["reason"] == "COMPILED_NOT_EXECUTED"):
        return "FIXTURE_PASS"
    line = result["line"]
    if (exit_code == 1 and result["status"] == "FAIL" and result["failed"] == 1
            and result["reason"] in ("SYNTAX_ERROR", "INVALID_SOURCE")
            and (line is None or type(line) is int and line >= 1)):
        return "FIXTURE_FAIL"
    raise EvidenceBlocked(code)


_BROWSER_FIELDS = {"accessibility","axe","axe_script_sha256","boundary","browser_sha256",
                   "chromium","database_journeys","playwright","release_authorized","sandbox",
                   "scope","sqlite","status","target_status"}
_BROWSER_BOUNDARY = {"docker_socket_inaccessible","fixture_read_only","host_environment_absent",
                     "host_secret_inaccessible","loopback_only","no_effective_caps",
                     "no_new_privileges","nonroot","root_read_only"}
_BROWSER_VERIFIER = Path(__file__).resolve().parent / "browser-accessibility" / "verify_native_report.py"
_BROWSER_MAX = 512 * 1024

def _browser_status(artifact: bytes, binding: dict, exit_code: int) -> str:
    """Re-evaluate a bounded historical native fixture report, not target execution."""
    code = "ARTIFACT_CONTRACT"
    result = _decode(artifact, _BROWSER_FIELDS, code)
    if (exit_code != 0 or result["scope"] != "self-authored three-rule accessibility and SQLite fixture only"
            or result["playwright"] != binding["tool_version"]
            or result["browser_sha256"] != binding["tool_sha256"]
            or result["axe_script_sha256"] != "7dbfabdfc6062936d79c873ddbb5f811a1219fca3928bd8cc9dd81f1e65f4720"
            or type(result["boundary"]) is not dict or set(result["boundary"]) != _BROWSER_BOUNDARY):
        raise EvidenceBlocked(code)
    try:
        # This is a fixed, operator-owned verifier path, never a path from a receipt.
        verifier = runpy.run_path(str(_BROWSER_VERIFIER))["verify"]
        verdict = verifier(result)
    except (ValueError, TypeError, KeyError, IndexError, AttributeError, RecursionError, OverflowError) as exc:
        raise EvidenceBlocked(code) from exc
    if verdict != {"status":"FIXTURE_EVIDENCE_MATCH","raw_axe_cases":5,"database_cases":4,
                   "target_status":"NOT_TESTED","release_authorized":False}:
        raise EvidenceBlocked(code)
    return "FIXTURE_PASS"


def verify_fixture_evidence(payload: bytes, signature: bytes, artifact: bytes,
                           expected: dict, public_keys: Mapping[str, bytes],
                           revoked: Collection[tuple[str, str]], ledger: EvidenceLedger, *,
                           now: int, request_id: str | None = None) -> dict:
    """Verify a bounded allowlisted historical fixture result and consume its receipt."""
    if type(payload) is not bytes or not 1 <= len(payload) <= _MAX_BYTES:
        raise EvidenceBlocked("EVIDENCE_SIZE")
    if type(artifact) is not bytes or not 1 <= len(artifact) <= _BROWSER_MAX:
        raise EvidenceBlocked("ARTIFACT_SIZE")
    receipt = _decode(payload, _FIELDS, "INVALID_EVIDENCE")
    binding = receipt["binding"]
    if (type(receipt["schema_version"]) is not int or receipt["schema_version"] != 1
            or not _matches(_ID, receipt["receipt_id"])
            or not _matches(_SHA256, receipt["artifact_sha256"])
            or not _valid_binding(binding) or not _valid_binding(expected)
            or any(type(receipt[key]) is not int for key in
                   ("started_at", "finished_at", "elapsed_ms", "exit_code"))):
        raise EvidenceBlocked("INVALID_EVIDENCE")
    if binding != expected:
        raise EvidenceBlocked("EVIDENCE_BINDING_MISMATCH")
    if binding["adapter_id"] == "python-syntax" and len(artifact) > _MAX_BYTES:
        raise EvidenceBlocked("ARTIFACT_SIZE")
    issuer = binding["issuer"]
    if issuer not in public_keys:
        raise EvidenceBlocked("UNTRUSTED_EVIDENCE_ISSUER")
    try:
        verify_signature(_PREFIX, payload, signature, public_keys[issuer])
    except SignatureBlocked as exc:
        raise EvidenceBlocked(str(exc)) from exc
    if (issuer, receipt["receipt_id"]) in revoked:
        raise EvidenceBlocked("REVOKED_RECEIPT")
    start, end, elapsed = (receipt[key] for key in ("started_at", "finished_at", "elapsed_ms"))
    if (type(now) is not int or not 0 <= start <= end <= now or now - end > 300
            or not 0 <= elapsed <= 60_000 or abs((end - start) * 1000 - elapsed) >= 1000):
        raise EvidenceBlocked("EVIDENCE_OUTSIDE_WINDOW")
    artifact_sha256 = hashlib.sha256(artifact).hexdigest()
    if artifact_sha256 != receipt["artifact_sha256"]:
        raise EvidenceBlocked("ARTIFACT_DIGEST_MISMATCH")
    if binding["adapter_id"] == MEDIA_FIXTURE:
        try:
            status = classify_fixture(artifact, binding, receipt["exit_code"])
        except ValueError as exc:
            raise EvidenceBlocked("ARTIFACT_CONTRACT") from exc
    elif binding["adapter_id"] == "python-syntax":
        status = _syntax_status(artifact, binding, receipt["exit_code"])
    else:
        status = _browser_status(artifact, binding, receipt["exit_code"])
    receipt_sha256 = hashlib.sha256(payload).hexdigest()
    verdict = {"status": status, "receipt_sha256": receipt_sha256, "artifact_sha256": artifact_sha256,
               "execution_authorized": False, "release_authorized": False}
    observation = {**verdict, "binding": binding, "receipt_id": receipt["receipt_id"],
                   "finished_at": end, "exit_code": receipt["exit_code"]}
    ledger.consume(issuer, receipt["receipt_id"], binding["tenant"], binding["run_id"],
                   binding["check_id"], binding["attempt_id"], receipt_sha256,
                   observation=observation, request_id=request_id)
    return verdict

def verify_syntax_evidence(payload: bytes, signature: bytes, artifact: bytes,
                           expected: dict, public_keys: Mapping[str, bytes],
                           revoked: Collection[tuple[str, str]], ledger: EvidenceLedger, *,
                           now: int) -> dict:
    """Preserve the original syntax-only entry point for existing callers."""
    if type(expected) is not dict or expected.get("adapter_id") != "python-syntax":
        raise EvidenceBlocked("INVALID_EVIDENCE")
    return verify_fixture_evidence(payload, signature, artifact, expected, public_keys,
                                   revoked, ledger, now=now)
