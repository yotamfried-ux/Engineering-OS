"""Separate, bounded historical fixture evidence intake. No dispatch authority."""
from dataclasses import dataclass
import base64
import binascii
import json
import re
from http import HTTPStatus
from collections.abc import Mapping

from admitted_fixture import AdmissionBlocked
from evidence_attestation import EvidenceBlocked
from plan_store import PlanStoreBlocked
from research_report import ReportBlocked
from research_api import _authenticated_tenant, _configured_credentials, _reply, _unique_fields

_ROUTE="/v1/fixture-evidence"
_MAX_BODY=750_000
_FIELDS={"request_id","run_id","check_id","attempt_id","receipt","signature","artifact"}
_ID=re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,127}")
_RUN=re.compile(r"[A-Za-z0-9_.:-]{1,128}")
_CHECK=re.compile(r"[A-Za-z0-9_.:/-]{1,512}")
_LENGTH=re.compile(r"[0-9]{1,9}",re.ASCII)

@dataclass(frozen=True)
class Collector:
    identity: str
    public_keys: Mapping[str,bytes]
    revoked: frozenset[tuple[str,str]]

def _decode(value,limit,exact=None):
    if type(value) is not str or len(value)>4*((limit+2)//3):
        raise ValueError()
    raw=base64.b64decode(value,validate=True)
    if not 0<len(raw)<=limit or (exact is not None and len(raw)!=exact):
        raise ValueError()
    if base64.b64encode(raw).decode("ascii")!=value:
        raise ValueError()
    return raw

def collector_api(app,admissions,ledger,collectors,*,clock):
    """Wrap reader API with separately provisioned collector credentials.

    Caller owns transport security, token segregation, timeouts and rate limits.
    The collector cannot register admissions or submit expected bindings.
    """
    credentials=_configured_credentials(collectors)
    if any(type(c) is not Collector or not _ID.fullmatch(c.identity) for _,c in credentials):
        raise ValueError("INVALID_COLLECTOR_CONFIGURATION")

    def application(environ,start_response):
        if environ.get("PATH_INFO")!=_ROUTE:
            return app(environ,start_response)
        def reply(status,code,headers=()):
            return _reply(start_response,HTTPStatus(status),{"error":code},headers)
        collector=_authenticated_tenant(environ,credentials)
        if collector is None:
            return reply(401,"UNAUTHORIZED",(("WWW-Authenticate","Bearer"),))
        if environ.get("QUERY_STRING"):
            return reply(400,"INVALID_REQUEST")
        if environ.get("REQUEST_METHOD")!="POST":
            return reply(405,"METHOD_NOT_ALLOWED",(("Allow","POST"),))
        if environ.get("CONTENT_TYPE","").split(";",1)[0].strip().lower()!="application/json":
            return reply(415,"JSON_REQUIRED")
        length=environ.get("CONTENT_LENGTH","")
        if not _LENGTH.fullmatch(length) or environ.get("HTTP_TRANSFER_ENCODING"):
            return reply(411,"CONTENT_LENGTH_REQUIRED")
        size=int(length)
        if size>_MAX_BODY:
            return reply(413,"REQUEST_TOO_LARGE")
        raw=environ["wsgi.input"].read(size)
        try:
            doc=json.loads(raw.decode("utf-8"),object_pairs_hook=_unique_fields)
            if len(raw)!=size or type(doc) is not dict or set(doc)!=_FIELDS:
                raise ValueError()
            for key,pattern in (("request_id",_ID),("run_id",_RUN),("check_id",_CHECK),("attempt_id",_RUN)):
                if type(doc[key]) is not str or not pattern.fullmatch(doc[key]):
                    raise ValueError()
            payload=_decode(doc["receipt"],16384)
            signature=_decode(doc["signature"],64,64)
            artifact=_decode(doc["artifact"],512*1024)
        except (ValueError,TypeError,RecursionError,binascii.Error):
            return reply(400,"INVALID_REQUEST")
        try:
            result=admissions.accept(tenant=collector.identity,request_id=doc["request_id"],
                run_id=doc["run_id"],check_id=doc["check_id"],attempt_id=doc["attempt_id"],
                payload=payload,signature=signature,artifact=artifact,public_keys=collector.public_keys,
                revoked=collector.revoked,ledger=ledger,now=int(clock()))
        except AdmissionBlocked as exc:
            if str(exc)=="ADMISSION_NOT_FOUND": return reply(404,"NOT_FOUND")
            if str(exc) in ("ADMISSION_STORE_UNAVAILABLE","STORED_ADMISSION_INVALID"):
                return reply(503,"INTAKE_UNAVAILABLE")
            return reply(422,"EVIDENCE_REJECTED")
        except EvidenceBlocked as exc:
            if str(exc)=="EVIDENCE_REPLAY": return reply(409,"EVIDENCE_REPLAY")
            if str(exc) in ("EVIDENCE_LEDGER_UNAVAILABLE","SIGNATURE_VERIFIER_UNAVAILABLE"):
                return reply(503,"INTAKE_UNAVAILABLE")
            return reply(422,"EVIDENCE_REJECTED")
        except (ReportBlocked,PlanStoreBlocked):
            return reply(503,"INTAKE_UNAVAILABLE")
        return _reply(start_response,HTTPStatus.OK,result)
    return application
