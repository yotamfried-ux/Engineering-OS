"""Version 1 minimized feedback intake. No promotion or execution authority."""
import hashlib
import json
import re

_FIELDS={"schema_version","event_kind","tenant","target","scope","check_id","finding_code",
         "engine_sha","policy_sha256","adapter_sha256","evidence_sha256","run_id","report_version",
         "locator_sha256","severity","label"}
_TARGET={"repository","commit","tree"}
_SHA1=re.compile(r"[a-f0-9]{40}")
_SHA256=re.compile(r"[a-f0-9]{64}")
_ID=re.compile(r"[A-Za-z0-9][A-Za-z0-9_.:-]{0,127}")
_REPO=re.compile(r"[A-Za-z0-9][A-Za-z0-9-]{0,38}/[A-Za-z0-9_][A-Za-z0-9_.-]{0,99}")
_CODE=re.compile(r"[A-Z][A-Z0-9_]{0,63}")


def _match(pattern,x):
    return type(x) is str and pattern.fullmatch(x) is not None


def _hash(domain, data):
    raw=json.dumps(data,sort_keys=True,separators=(",",":"),allow_nan=False).encode("ascii")
    return hashlib.sha256(domain+b"\x00"+raw).hexdigest()


def normalize(event):
    """Validate and minimize fields. The supplied label cannot imply adjudication.

    A fingerprint groups the same observation class/location on one exact target
    across repeat runs. It is not a unique event ID or confirmation.
    """
    if type(event) is not dict or set(event)!=_FIELDS:
        raise ValueError("INVALID_FEEDBACK_FIELDS")
    target=event["target"]
    if (type(event["schema_version"]) is not int or event["schema_version"]!=1
            or event["event_kind"] not in ("SOURCE_FINDING","COVERAGE_GAP","TOOL_ERROR","RUNTIME_OBSERVATION")
            or event["scope"] not in ("static","fixture","runtime","unknown")
            or event["label"]!="PENDING_REVIEW"
            or event["severity"] not in ("UNKNOWN","LOW","MEDIUM","HIGH","CRITICAL")
            or not _match(_CODE,event["finding_code"])
            or not all(_match(_ID,event[k]) for k in ("tenant","check_id","run_id","report_version"))
            or type(target) is not dict or set(target)!=_TARGET or not _match(_REPO,target["repository"])
            or not all(_match(_SHA1,x) for x in (target["commit"],target["tree"],event["engine_sha"]))
            or not all(_match(_SHA256,event[k]) for k in ("policy_sha256","adapter_sha256","evidence_sha256","locator_sha256"))):
        raise ValueError("INVALID_FEEDBACK_OBSERVATION")
    data={**event,"target":dict(target)}
    keys=("tenant","target","scope","check_id","event_kind","finding_code","locator_sha256")
    group={k:data[k] for k in keys}
    return {**data,"event_id":_hash(b"eve-feedback-event/v1",data),
            "fingerprint":_hash(b"eve-feedback-observation-group/v1",group),
            "release_authorized":False}


def candidate_state(_observation):
    """Intake never qualifies a candidate from an observation, even if repeated."""
    return "HOLD_FOR_INDEPENDENT_REVIEW"
