"""Local append-only observation prototype; trusted caller supplies the tenant.

No network, credential lookup, adjudication, target execution or promotion.
SQLite constraints/checksums guard local consistency, not a malicious operator.
"""
from contextlib import closing
import hashlib
import json
from pathlib import Path
import re
import sqlite3

from .observation import normalize

_TENANT=re.compile(r"[A-Za-z0-9][A-Za-z0-9_.:-]{0,127}")
_DIGEST=re.compile(r"[a-f0-9]{64}")
_MAX_BYTES=8192
_MAX_TENANT=5000
_MAX_TOTAL=20000
_MAX_PAGE=100
_SCHEMA="""
CREATE TABLE IF NOT EXISTS feedback_observations(
 tenant TEXT NOT NULL, event_id TEXT NOT NULL, fingerprint TEXT NOT NULL,
 payload BLOB NOT NULL CHECK(typeof(payload)='blob' AND length(payload) BETWEEN 1 AND 8192),
 payload_sha256 TEXT NOT NULL,
 PRIMARY KEY(tenant,event_id));
CREATE INDEX IF NOT EXISTS feedback_observation_group
 ON feedback_observations(tenant,fingerprint,event_id);
CREATE TRIGGER IF NOT EXISTS feedback_observations_no_update BEFORE UPDATE ON feedback_observations
 BEGIN SELECT RAISE(ABORT,'APPEND_ONLY'); END;
CREATE TRIGGER IF NOT EXISTS feedback_observations_no_delete BEFORE DELETE ON feedback_observations
 BEGIN SELECT RAISE(ABORT,'APPEND_ONLY'); END;
CREATE TRIGGER IF NOT EXISTS feedback_observations_no_replace BEFORE INSERT ON feedback_observations
 WHEN EXISTS(SELECT 1 FROM feedback_observations WHERE tenant=NEW.tenant AND event_id=NEW.event_id)
 BEGIN SELECT RAISE(ABORT,'APPEND_ONLY'); END;
"""
_ROW="tenant,event_id,fingerprint,CASE WHEN length(payload) BETWEEN 1 AND 8192 THEN payload END,payload_sha256"
_SELECT="SELECT "+_ROW+" FROM feedback_observations"
_FIND=_SELECT+" WHERE tenant=? AND event_id=?"


class LedgerBlocked(ValueError):
    """Feedback is invalid, outside trusted scope or unavailable."""


def _is(pattern,x):
    return type(x) is str and pattern.fullmatch(x) is not None


def _tenant(value):
    if not _is(_TENANT,value):
        raise LedgerBlocked("INVALID_FEEDBACK_TENANT")


def _bytes(value):
    return json.dumps(value,sort_keys=True,separators=(",",":"),allow_nan=False).encode("ascii")


def _digest(raw):
    return hashlib.sha256(raw).hexdigest()


def _checked(row,tenant):
    owner,event_id,fingerprint,raw,digest=row
    try:
        if (owner!=tenant or not _is(_DIGEST,event_id) or not _is(_DIGEST,fingerprint)
                or type(raw) is not bytes or not 1<=len(raw)<=_MAX_BYTES or _digest(raw)!=digest):
            raise ValueError()
        record=json.loads(raw)
        if type(record) is not dict or _bytes(record)!=raw:
            raise ValueError()
        derived={k:v for k,v in record.items() if k not in {"event_id","fingerprint","release_authorized"}}
        normalized=normalize(derived)
        if (_bytes(normalized)!=raw or normalized["tenant"]!=tenant
                or normalized["event_id"]!=event_id or normalized["fingerprint"]!=fingerprint):
            raise ValueError()
        return normalized
    except (ValueError,TypeError,RecursionError) as exc:
        raise LedgerBlocked("STORED_FEEDBACK_INVALID") from exc


class FeedbackLedger:
    """Single local operator-owned database, only for pending observations.

    Tenant identity must come from a trusted boundary, not from the event.
    No signed reviewer evidence or persistence/retention policy is provided.
    """
    def __init__(self,path:Path):
        self.path=path
        try:
            with closing(self._connect()) as conn:
                conn.executescript(_SCHEMA)
        except sqlite3.Error as exc:
            raise LedgerBlocked("FEEDBACK_STORE_UNAVAILABLE") from exc

    def _connect(self):
        return sqlite3.connect(self.path,timeout=5)

    def append(self,tenant,event):
        _tenant(tenant)
        record=normalize(event)
        if record["tenant"]!=tenant:
            raise LedgerBlocked("INVALID_FEEDBACK_TENANT")
        raw=_bytes(record)
        if not 1<=len(raw)<=_MAX_BYTES:
            raise LedgerBlocked("FEEDBACK_SIZE_LIMIT")
        keys=(tenant,record["event_id"])
        try:
            with closing(self._connect()) as conn,conn:
                conn.execute("BEGIN IMMEDIATE")
                prior=conn.execute(_FIND,keys).fetchone()
                if prior is not None:
                    if _checked(prior,tenant)!=record:
                        raise LedgerBlocked("FEEDBACK_IDENTITY_CONFLICT")
                    return record,False
                if conn.execute("SELECT COUNT(*) FROM feedback_observations WHERE tenant=?",
                                (tenant,)).fetchone()[0]>=_MAX_TENANT:
                    raise LedgerBlocked("FEEDBACK_TENANT_CAPACITY")
                if conn.execute("SELECT COUNT(*) FROM feedback_observations").fetchone()[0]>=_MAX_TOTAL:
                    raise LedgerBlocked("FEEDBACK_STORE_CAPACITY")
                conn.execute("INSERT INTO feedback_observations VALUES (?,?,?,?,?)",
                             (*keys,record["fingerprint"],raw,_digest(raw)))
                return record,True
        except sqlite3.Error as exc:
            raise LedgerBlocked("FEEDBACK_STORE_UNAVAILABLE") from exc

    def get(self,tenant,event_id):
        _tenant(tenant)
        if not _is(_DIGEST,event_id):
            raise LedgerBlocked("INVALID_FEEDBACK_QUERY")
        try:
            with closing(self._connect()) as conn:
                row=conn.execute(_FIND,(tenant,event_id)).fetchone()
                return None if row is None else _checked(row,tenant)
        except sqlite3.Error as exc:
            raise LedgerBlocked("FEEDBACK_STORE_UNAVAILABLE") from exc

    def group(self,tenant,fingerprint,*,after_event_id=None,limit=50):
        _tenant(tenant)
        if (not _is(_DIGEST,fingerprint) or after_event_id is not None and not _is(_DIGEST,after_event_id)
                or type(limit) is not int or not 1<=limit<=_MAX_PAGE):
            raise LedgerBlocked("INVALID_FEEDBACK_QUERY")
        try:
            with closing(self._connect()) as conn:
                rows=conn.execute(_SELECT+" WHERE tenant=? AND fingerprint=? AND event_id>?"
                                  " ORDER BY event_id LIMIT ?",
                                  (tenant,fingerprint,after_event_id or "",limit)).fetchall()
                return [_checked(row,tenant) for row in rows]
        except sqlite3.Error as exc:
            raise LedgerBlocked("FEEDBACK_STORE_UNAVAILABLE") from exc
