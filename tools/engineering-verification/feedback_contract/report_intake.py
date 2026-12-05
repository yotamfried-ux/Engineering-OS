"""Offline eligibility check for a future provenance-bearing static report.

Expected binding comes from trusted operator storage, never the report.
Produces one normalized pending observation; it never writes, signs or confirms.
"""
import hashlib
import hmac
import json
import re

from .observation import normalize

_MAX_REPORT_BYTES=512*1024
_MAX_FINDINGS=256
_SHA256=re.compile(r"[a-f0-9]{64}")
_FIELDS={"tenant","target","engine_sha","policy_sha256","adapter_sha256","evidence_sha256",
         "run_id","report_version","check_id","finding_code","locator_sha256"}
_IDENTITY={"check_id","finding_code","locator_sha256"}
_OBSERVATION=_IDENTITY | {"adapter_sha256","severity"}


class ReportIneligible(ValueError):
    """Report cannot be safely projected into the observation ledger."""


def _unique(pairs):
    row=dict(pairs)
    if len(row)!=len(pairs):
        raise ValueError()
    return row


def prepare_pending_observation(raw, expected):
    if type(expected) is not dict or set(expected)!=_FIELDS:
        raise ReportIneligible("REPORT_EXPECTED_BINDING_INVALID")
    digest=expected["evidence_sha256"]
    if type(digest) is not str or not _SHA256.fullmatch(digest):
        raise ReportIneligible("REPORT_EXPECTED_BINDING_INVALID")
    if type(raw) is not bytes or not 1<=len(raw)<=_MAX_REPORT_BYTES:
        raise ReportIneligible("REPORT_BYTES_UNAVAILABLE")
    if not hmac.compare_digest(hashlib.sha256(raw).hexdigest(),digest):
        raise ReportIneligible("REPORT_EVIDENCE_DIGEST_MISMATCH")
    try:
        report=json.loads(raw.decode("utf-8"),object_pairs_hook=_unique)
    except (ValueError,RecursionError) as exc:
        raise ReportIneligible("REPORT_INVALID") from exc
    if type(report) is not dict:
        raise ReportIneligible("REPORT_INVALID")
    if (report.get("schema")!=expected["report_version"] or report.get("execution_id")!=expected["run_id"]
            or report.get("target")!=expected["target"] or report.get("decision")!="NO_GO"
            or report.get("release_authorized") is not False or report.get("target_code_executed") is not False):
        raise ReportIneligible("REPORT_CONTEXT_MISMATCH")
    provenance=report.get("feedback_provenance")
    if provenance is None:
        raise ReportIneligible("REPORT_FEEDBACK_PROVENANCE_UNAVAILABLE")
    if provenance!={k:expected[k] for k in ("engine_sha","policy_sha256")}:
        raise ReportIneligible("REPORT_CONTEXT_MISMATCH")
    observations=report.get("feedback_observations")
    if type(observations) is not list or not 1<=len(observations)<=_MAX_FINDINGS:
        raise ReportIneligible("REPORT_OBSERVATION_UNBOUND")
    matching=[row for row in observations if type(row) is dict and
              all(row.get(key)==expected[key] for key in _IDENTITY)]
    if (len(matching)!=1 or set(matching[0])!=_OBSERVATION
            or matching[0]["adapter_sha256"]!=expected["adapter_sha256"]):
        raise ReportIneligible("REPORT_OBSERVATION_UNBOUND")
    data={**expected,"schema_version":1,"event_kind":"SOURCE_FINDING","scope":"static",
          "severity":matching[0]["severity"],"label":"PENDING_REVIEW"}
    try:
        return normalize(data)
    except ValueError as exc:
        raise ReportIneligible("REPORT_EXPECTED_BINDING_INVALID") from exc


def append_pending_report(ledger, tenant, raw, registration):
    """Explicit offline write by trusted caller; not a network or auto-ingest hook."""
    if type(registration) is not dict or registration.get("tenant")!=tenant:
        raise ReportIneligible("REPORT_TENANT_MISMATCH")
    record=prepare_pending_observation(raw,registration)
    pending={k:v for k,v in record.items() if k not in {"event_id","fingerprint","release_authorized"}}
    return ledger.append(tenant,pending)
