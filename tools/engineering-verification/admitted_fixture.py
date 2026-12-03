"""Operator-owned immutable context for *historical fixture receipt intake*.

No execution/dispatch authority. The operator registers independently acquired
artifact bytes' digest and trusted plan bindings, never caller receipt claims.
The local database must be protected by the service operator.
"""
from contextlib import closing
import hashlib
import json
from pathlib import Path
import re
import sqlite3

from evidence_attestation import _valid_binding, _unique_pairs
from research_report import _plan, _bound, accept_fixture, ReportBlocked
from plan_store import PlanStoreBlocked

_ID=re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,127}")
_DIGEST=re.compile(r"[a-f0-9]{64}")
_SCHEMA="""CREATE TABLE IF NOT EXISTS fixture_admissions (
    tenant TEXT NOT NULL, request_id TEXT NOT NULL, run_id TEXT NOT NULL,
    check_id TEXT NOT NULL, attempt_id TEXT NOT NULL, payload BLOB NOT NULL,
    sha256 TEXT NOT NULL, PRIMARY KEY(tenant,run_id,check_id,attempt_id))"""
_LOOKUP="""SELECT payload,sha256 FROM fixture_admissions
    WHERE tenant=? AND request_id=? AND run_id=? AND check_id=? AND attempt_id=?"""
_FIELDS={"tenant","request_id","binding","artifact_sha256","registered_at","expires_at",
         "scope","execution_authorized","release_authorized"}

class AdmissionBlocked(ValueError):
    pass

def canonical(value):
    return json.dumps(value,sort_keys=True,separators=(",",":"),allow_nan=False).encode("utf-8")

def digest(value):
    return hashlib.sha256(value).hexdigest()

def valid_id(value):
    return type(value) is str and _ID.fullmatch(value) is not None

def valid_digest(value):
    return type(value) is str and _DIGEST.fullmatch(value) is not None

def valid_window(start,end):
    return type(start) is int and type(end) is int and 0<=start<end<=start+300

def identity(doc):
    binding=doc["binding"]
    return (doc["tenant"],doc["request_id"],binding["run_id"],binding["check_id"],binding["attempt_id"])

def checked(row,key):
    raw,sha=row
    try:
        if type(raw) is not bytes or not 0<len(raw)<=16384 or digest(raw)!=sha:
            raise ValueError()
        doc=json.loads(raw.decode(),object_pairs_hook=_unique_pairs)
        if (type(doc) is not dict or set(doc)!=_FIELDS or canonical(doc)!=raw
                or not valid_id(doc["tenant"]) or not valid_id(doc["request_id"])
                or not _valid_binding(doc["binding"]) or doc["binding"]["tenant"]!=doc["tenant"]
                or not valid_digest(doc["artifact_sha256"])
                or not valid_window(doc["registered_at"],doc["expires_at"])
                or doc["scope"]!="HISTORICAL_FIXTURE_ONLY" or doc["execution_authorized"] is not False
                or doc["release_authorized"] is not False or identity(doc)!=key):
            raise ValueError()
        return doc
    except (ValueError,TypeError,KeyError,RecursionError) as exc:
        raise AdmissionBlocked("STORED_ADMISSION_INVALID") from exc

class FixtureAdmissions:
    def __init__(self,path:Path,plans):
        self.path=path
        self.plans=plans
        try:
            with closing(self.connect()) as conn,conn:
                conn.execute(_SCHEMA)
        except sqlite3.Error as exc:
            raise AdmissionBlocked("ADMISSION_STORE_UNAVAILABLE") from exc

    def connect(self):
        return sqlite3.connect(self.path,timeout=5)

    def register(self,*,tenant,request_id,binding,artifact_sha256,expires_at,now):
        """Trusted internal entry point, not a public HTTP API."""
        if not valid_window(now,expires_at):
            raise AdmissionBlocked("INVALID_ADMISSION_WINDOW")
        if (not valid_id(tenant) or not valid_id(request_id) or not _valid_binding(binding)
                or binding["tenant"]!=tenant or not valid_digest(artifact_sha256)):
            raise AdmissionBlocked("INVALID_ADMISSION_BINDING")
        try:
            plan,doc,checks=_plan(self.plans,tenant,request_id)
            _bound(plan,doc,checks,tenant,binding)
        except (ReportBlocked,PlanStoreBlocked) as exc:
            raise AdmissionBlocked("INVALID_ADMISSION_BINDING") from exc
        record={"tenant":tenant,"request_id":request_id,"binding":binding,
                "artifact_sha256":artifact_sha256,"registered_at":now,"expires_at":expires_at,
                "scope":"HISTORICAL_FIXTURE_ONLY","execution_authorized":False,"release_authorized":False}
        raw=canonical(record)
        key=identity(record)
        try:
            with closing(self.connect()) as conn,conn:
                conn.execute("BEGIN IMMEDIATE")
                prior=conn.execute(_LOOKUP,key).fetchone()
                if prior is not None:
                    existing=checked(prior,key)
                    if existing!=record:
                        raise AdmissionBlocked("ADMISSION_CONFLICT")
                    return existing
                conn.execute("INSERT INTO fixture_admissions VALUES (?,?,?,?,?,?,?)",(*key,raw,digest(raw)))
        except sqlite3.IntegrityError as exc:
            raise AdmissionBlocked("ADMISSION_CONFLICT") from exc
        except sqlite3.Error as exc:
            raise AdmissionBlocked("ADMISSION_STORE_UNAVAILABLE") from exc
        return json.loads(raw)

    def accept(self,*,tenant,request_id,run_id,check_id,attempt_id,payload,signature,
               artifact,public_keys,revoked,ledger,now):
        """Resolve expected identity from the protected store, never the receipt."""
        key=(tenant,request_id,run_id,check_id,attempt_id)
        if (not all(valid_id(x) for x in (tenant,request_id))
                or any(type(x) is not str or not 1<=len(x)<=512 for x in key[2:])):
            raise AdmissionBlocked("ADMISSION_NOT_FOUND")
        try:
            with closing(self.connect()) as conn:
                row=conn.execute(_LOOKUP,key).fetchone()
        except sqlite3.Error as exc:
            raise AdmissionBlocked("ADMISSION_STORE_UNAVAILABLE") from exc
        if row is None:
            raise AdmissionBlocked("ADMISSION_NOT_FOUND")
        record=checked(row,key)
        if type(now) is not int or not record["registered_at"]<=now<record["expires_at"]:
            raise AdmissionBlocked("ADMISSION_EXPIRED")
        if (type(artifact) is not bytes or not 0<len(artifact)<=512*1024
                or digest(artifact)!=record["artifact_sha256"]):
            raise AdmissionBlocked("ADMITTED_ARTIFACT_MISMATCH")
        return accept_fixture(self.plans,ledger,tenant,request_id,record["binding"],
                              payload,signature,artifact,public_keys,revoked,now=now)
