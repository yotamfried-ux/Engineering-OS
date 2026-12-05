"""Pure processing-manifest accounting for versioned, admitted artifacts.

The caller must authenticate/freeze the oracle and independently acquire the
hash map; target manifests must not supply either. No media is parsed here.
"""

from collections import Counter, defaultdict
import re

_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.:-]{0,127}")
_SHA256 = re.compile(r"[a-f0-9]{64}")
_LIMIT = 4096
_MAX_MS = 7 * 24 * 3600 * 1000


def _id(x):
    return type(x) is str and _ID.fullmatch(x) is not None


def _hash(x):
    return type(x) is str and _SHA256.fullmatch(x) is not None


def _ms(x):
    return type(x) is int and 0 <= x <= _MAX_MS


def _time(row):
    return (_ms(row.get("start_ms")) and _ms(row.get("end_ms"))
            and row["start_ms"] < row["end_ms"])


def _rows(x):
    return type(x) is list and len(x) <= _LIMIT and all(type(row) is dict for row in x)


def _valid_oracle(row):
    fields = {"input_id", "expected"}
    if not _id(row.get("input_id")):
        return False
    if row.get("expected") == "OUTPUT":
        return (set(row) == fields | {"identity_id","start_ms","end_ms","tolerance_ms"}
                and _id(row["identity_id"]) and _time(row)
                and _ms(row["tolerance_ms"]))
    return (row.get("expected") == "REJECTED" and set(row) == fields | {"reason"}
            and _id(row["reason"]))


def _valid_event(row):
    fields = {"input_id", "state"}
    if not _id(row.get("input_id")):
        return False
    if row.get("state") == "OUTPUT":
        return set(row) == fields | {"output_id"} and _id(row["output_id"])
    return (row.get("state") in ("REJECTED", "FAILED")
            and fields <= set(row) <= fields | {"reason"}
            and ("reason" not in row or _id(row["reason"])))


def _valid_output(row):
    return (set(row) == {"output_id","input_id","sha256","identity_id","start_ms","end_ms"}
            and all(_id(row[k]) for k in ("output_id","input_id","identity_id"))
            and _hash(row["sha256"]) and _time(row))


def evaluate(oracle, events, outputs, independent_hashes, *, complete):
    """Return deterministic scoped findings; never promote target/release status.

    `complete` is a trusted capture property, not a target PASS claim. A PASS
    covers accounting, declared interval/identity fields, and observed bytes.
    To certify content, an independent audiovisual observer is still needed.
    """
    findings, blockers = [], []
    def add(items, code, **location):
        items.append({"code": code, **location})

    def report():
        return {"schema_version":1, "scope":"PROCESSING_MANIFEST_ACCOUNTING",
                "status":"FAIL" if findings else "BLOCKED" if blockers else "PASS",
                "findings":findings, "blockers":blockers,
                "content_identity_verified":False, "target_status":"NOT_TESTED",
                "execution_authorized":False, "release_authorized":False}

    if (not _rows(oracle) or not oracle or not all(_valid_oracle(row) for row in oracle)
            or len({row["input_id"] for row in oracle}) != len(oracle)):
        add(blockers, "INDEPENDENT_ORACLE_INVALID_OR_MISSING")
        return report()
    if complete is not True:
        add(blockers, "CAPTURE_NOT_COMPLETE")
        return report()
    if not _rows(events) or not all(_valid_event(row) for row in events):
        add(findings, "INVALID_EVENT_MANIFEST")
        return report()
    if not _rows(outputs) or not all(_valid_output(row) for row in outputs):
        add(findings, "INVALID_OUTPUT_MANIFEST")
        return report()
    if (type(independent_hashes) is not dict or len(independent_hashes) > _LIMIT
            or not all(_id(k) and _hash(v) for k,v in independent_hashes.items())):
        add(blockers, "INDEPENDENT_HASH_MAP_INVALID")
        independent_hashes = {}

    indexed = {x["input_id"]:x for x in oracle}
    by_input_events, by_input_outputs = defaultdict(list), defaultdict(list)
    output_counts = Counter(row["output_id"] for row in outputs)
    for event in sorted(events, key=lambda x:(x["input_id"],x["state"],x.get("output_id",""),x.get("reason",""))):
        by_input_events[event["input_id"]].append(event)
        if event["input_id"] not in indexed:
            add(findings, "ORPHAN_EVENT", input_id=event["input_id"])
    for out in sorted(outputs, key=lambda x:(x["input_id"],x["output_id"],x["sha256"],x["identity_id"],x["start_ms"],x["end_ms"])):
        input_id, output_id = out["input_id"],out["output_id"]
        location = {"input_id":input_id,"output_id":output_id}
        by_input_outputs[input_id].append(out)
        if input_id not in indexed:
            add(findings, "ORPHAN_OUTPUT", **location)
        if output_counts[output_id] > 1:
            add(findings, "DUPLICATE_OUTPUT_ID", **location)
        expected_sha = independent_hashes.get(output_id)
        if expected_sha is None:
            add(blockers, "ARTIFACT_NOT_OBSERVED", **location)
        elif expected_sha != out["sha256"]:
            add(findings, "SHA256_MISMATCH", **location)
    for input_id, expected in sorted(indexed.items()):
        ends, artifacts = by_input_events[input_id], by_input_outputs[input_id]
        if len(ends) != 1:
            add(findings, "MISSING_TERMINAL" if not ends else "DUPLICATE_TERMINAL",
                input_id=input_id)
        else:
            event = ends[0]
            if event["state"] != expected["expected"]:
                add(findings, "WRONG_TERMINAL_STATE", input_id=input_id)
            elif event["state"] == "REJECTED" and event.get("reason") != expected["reason"]:
                add(findings, "REJECTION_REASON_MISMATCH", input_id=input_id)
        if expected["expected"] == "REJECTED":
            if artifacts:
                add(findings, "OUTPUT_FOR_REJECTED_INPUT", input_id=input_id)
            continue
        if len(artifacts) != 1:
            add(findings, "MISSING_OUTPUT" if not artifacts else "DUPLICATE_OUTPUT_FOR_INPUT",
                input_id=input_id)
            continue
        out = artifacts[0]
        location = {"input_id":input_id,"output_id":out["output_id"]}
        if len(ends) == 1 and ends[0].get("output_id") != out["output_id"]:
            add(findings, "OUTPUT_EVENT_MISMATCH", **location)
        if out["identity_id"] != expected["identity_id"]:
            add(findings, "IDENTITY_MISMATCH", **location)
        if any(abs(out[f] - expected[f]) > expected["tolerance_ms"] for f in ("start_ms","end_ms")):
            add(findings, "INTERVAL_MISMATCH", **location)
    observed_output_ids = set(output_counts)
    for output_id in sorted(independent_hashes.keys() - observed_output_ids):
        add(findings, "UNDECLARED_OBSERVED_ARTIFACT", output_id=output_id)
    return report()
