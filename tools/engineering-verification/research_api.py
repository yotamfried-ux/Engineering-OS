"""Tenant-authenticated WSGI boundary for the research planner."""

import base64
from collections.abc import Callable, Mapping
from dataclasses import dataclass
import hashlib
import hmac
from http import HTTPStatus
import json
from pathlib import Path
import re
import time

from acquisition.inventory import InventoryError
from evidence_attestation import EvidenceBlocked, EvidenceLedger
from research_report import ReportBlocked, build_report
from plan_store import PlanStore, PlanStoreBlocked
from policy.plan import PlanBlocked
from policy.scope_approval import ApprovalBlocked


_TOKEN = re.compile(r"Bearer ([A-Za-z0-9_-]{32,256})", re.ASCII | re.IGNORECASE)
_DIGEST = re.compile(r"[0-9a-f]{64}")
_PLAN_ROUTE = re.compile(r"/v1/plans/([A-Za-z0-9][A-Za-z0-9_.-]{0,127})")
_REPORT_ROUTE = re.compile(r"/v1/plans/([A-Za-z0-9][A-Za-z0-9_.-]{0,127})/reports/([A-Za-z0-9_.:-]{1,128})")
_LENGTH = re.compile(r"[0-9]{1,9}", re.ASCII)
_MAX_BODY = 180_000


@dataclass(frozen=True)
class Tenant:
    """Service-side configuration loaded from outside evaluated projects."""

    identity: str
    mirrors: Mapping[tuple[str, str], Path]
    policy: bytes
    public_keys: Mapping[str, bytes]
    revoked: frozenset[tuple[str, str]]


class RequestRejected(ValueError):
    def __init__(self, status: HTTPStatus, code: str):
        super().__init__(code)
        self.status = status


def _unique_fields(pairs: list[tuple]) -> dict:
    document = dict(pairs)
    if len(document) != len(pairs):
        raise ValueError("Duplicate field")
    return document


def _read_submission(environ: dict) -> tuple[bytes, bytes]:
    if environ.get("CONTENT_TYPE", "").split(";", 1)[0].strip().lower() != "application/json":
        raise RequestRejected(HTTPStatus.UNSUPPORTED_MEDIA_TYPE, "JSON_REQUIRED")
    length = environ.get("CONTENT_LENGTH", "")
    if not _LENGTH.fullmatch(length) or environ.get("HTTP_TRANSFER_ENCODING"):
        raise RequestRejected(HTTPStatus.LENGTH_REQUIRED, "CONTENT_LENGTH_REQUIRED")
    size = int(length)
    if size > _MAX_BODY:
        raise RequestRejected(HTTPStatus.REQUEST_ENTITY_TOO_LARGE, "REQUEST_TOO_LARGE")
    raw = environ["wsgi.input"].read(size)
    try:
        document = json.loads(raw.decode("utf-8"), object_pairs_hook=_unique_fields)
        if (len(raw) != size or type(document) is not dict
                or document.keys() != {"approval", "signature"}
                or any(type(field) is not str for field in document.values())):
            raise ValueError("Invalid request")
        return (base64.b64decode(document["approval"], validate=True),
                base64.b64decode(document["signature"], validate=True))
    except (ValueError, RecursionError) as exc:
        raise RequestRejected(HTTPStatus.BAD_REQUEST, "INVALID_REQUEST") from exc


def _reply(start_response, status: HTTPStatus, body: dict, headers: tuple = ()):
    payload = json.dumps(body, sort_keys=True, separators=(",", ":")).encode("utf-8")
    start_response(f"{status.value} {status.phrase}", [
        ("Content-Type", "application/json"),
        ("Content-Length", str(len(payload))),
        ("Cache-Control", "no-store"),
        *headers,
    ])
    return [payload]


def _configured_credentials(tenants):
    credentials = tuple(tenants.items())
    if any(not isinstance(key, str) or not _DIGEST.fullmatch(key) for key, _ in credentials):
        raise ValueError("Invalid token fingerprint")
    return credentials


def _authenticated_tenant(environ, credentials):
    authorization = _TOKEN.fullmatch(environ.get("HTTP_AUTHORIZATION", ""))
    if authorization is None:
        return None
    fingerprint = hashlib.sha256(authorization[1].encode("ascii")).hexdigest()
    return next((tenant for key, tenant in credentials if hmac.compare_digest(key, fingerprint)), None)


def research_api(store: PlanStore, tenants: Mapping[str, Tenant], *,
                 clock: Callable[[], float] = time.time,
                 evidence_ledger: EvidenceLedger | None = None) -> Callable:
    """Create a WSGI app using fingerprints for independently provisioned tokens.

    The host owns credential issuance, TLS, request timeouts and concurrency.
    The interface accepts only research approvals and reads historical drafts
    and fixture reports. Evidence intake is not exposed to clients.
    """
    credentials = _configured_credentials(tenants)

    def application(environ: dict, start_response):
        tenant = _authenticated_tenant(environ, credentials)
        if tenant is None:
            return _reply(start_response, HTTPStatus.UNAUTHORIZED, {"error": "UNAUTHORIZED"},
                          (("WWW-Authenticate", "Bearer"),))
        report_route = _REPORT_ROUTE.fullmatch(environ.get("PATH_INFO", ""))
        if report_route is not None:
            if environ.get("QUERY_STRING"):
                return _reply(start_response, HTTPStatus.BAD_REQUEST, {"error": "INVALID_REQUEST"})
            if environ.get("REQUEST_METHOD") != "GET":
                return _reply(start_response, HTTPStatus.METHOD_NOT_ALLOWED,
                              {"error": "METHOD_NOT_ALLOWED"}, (("Allow", "GET"),))
            if evidence_ledger is None:
                return _reply(start_response, HTTPStatus.SERVICE_UNAVAILABLE, {"error": "REPORT_NOT_CONFIGURED"})
            try:
                report = build_report(store, evidence_ledger, tenant.identity,
                                      report_route[1], report_route[2])
            except ReportBlocked as exc:
                status = (HTTPStatus.NOT_FOUND if str(exc) == "PLAN_NOT_FOUND"
                          else HTTPStatus.SERVICE_UNAVAILABLE)
                return _reply(start_response, status,
                              {"error": "NOT_FOUND" if status == HTTPStatus.NOT_FOUND else str(exc)})
            except (EvidenceBlocked, PlanStoreBlocked) as exc:
                return _reply(start_response, HTTPStatus.SERVICE_UNAVAILABLE, {"error": str(exc)})
            return _reply(start_response, HTTPStatus.OK, report)
        route = _PLAN_ROUTE.fullmatch(environ.get("PATH_INFO", ""))
        if route is None:
            return _reply(start_response, HTTPStatus.NOT_FOUND, {"error": "NOT_FOUND"})
        if environ.get("QUERY_STRING"):
            return _reply(start_response, HTTPStatus.BAD_REQUEST, {"error": "INVALID_REQUEST"})
        request_id = route[1]
        method = environ.get("REQUEST_METHOD")
        try:
            if method == "GET":
                plan = store.get(tenant.identity, request_id)
                if plan is None:
                    return _reply(start_response, HTTPStatus.NOT_FOUND, {"error": "NOT_FOUND"})
            elif method == "POST":
                payload, signature = _read_submission(environ)
                plan = store.submit(tenant.identity, request_id, tenant.mirrors, tenant.policy,
                                    payload, signature, tenant.public_keys, tenant.revoked, now=int(clock()))
            else:
                return _reply(start_response, HTTPStatus.METHOD_NOT_ALLOWED, {"error": "METHOD_NOT_ALLOWED"},
                              (("Allow", "GET, POST"),))
        except RequestRejected as exc:
            return _reply(start_response, exc.status, {"error": str(exc)})
        except ApprovalBlocked as exc:
            status = (HTTPStatus.SERVICE_UNAVAILABLE if str(exc) == "SIGNATURE_VERIFIER_UNAVAILABLE"
                      else HTTPStatus.FORBIDDEN)
            return _reply(start_response, status, {"error": str(exc)})
        except (InventoryError, PlanBlocked) as exc:
            return _reply(start_response, HTTPStatus.UNPROCESSABLE_ENTITY, {"error": str(exc)})
        except PlanStoreBlocked as exc:
            status = HTTPStatus.CONFLICT if str(exc) == "IDEMPOTENCY_CONFLICT" else HTTPStatus.SERVICE_UNAVAILABLE
            return _reply(start_response, status, {"error": str(exc)})
        return _reply(start_response, HTTPStatus.OK,
                      {"sha256": plan.sha256, "plan": json.loads(plan.payload)})

    return application
