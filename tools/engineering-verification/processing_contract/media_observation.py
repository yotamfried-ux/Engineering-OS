"""Apply independent, already-captured native video metadata to accounting.

No subprocess in the engine module. The qualified observer must run ffprobe
against those exact bytes, record exit/output and retain the raw evidence.
Only the local test harness invokes ffprobe, on self-generated data.
"""
from decimal import Decimal, ROUND_HALF_UP
import hashlib
import json
import re

from .accounting import evaluate, _hash, _id, _ms, _LIMIT

_DURATION = re.compile(r"[0-9]{1,6}(?:\.[0-9]{1,9})?")
_FIELDS = {"sha256", "probe_stdout_sha256", "duration_ms"}
_MAX_ARTIFACT = 16 * 1024 * 1024
_MAX_STDOUT = 16 * 1024


def _unique(pairs):
    value = dict(pairs)
    if len(value) != len(pairs):
        raise ValueError("DUPLICATE_NATIVE_METADATA_FIELD")
    return value


def observe_tool_output(artifact, stdout, exit_code):
    """Normalize bounded ffprobe JSON into a digest-bound observed fact."""
    if (type(exit_code) is not int or exit_code != 0 or type(artifact) is not bytes
            or not 1 <= len(artifact) <= _MAX_ARTIFACT or type(stdout) is not bytes
            or not 1 <= len(stdout) <= _MAX_STDOUT):
        raise ValueError("NATIVE_OBSERVATION_UNAVAILABLE")
    try:
        data = json.loads(stdout.decode(), object_pairs_hook=_unique)
        if (type(data) is not dict or not set(data) <= {"streams","programs","stream_groups"}
                or any(data.get(k, []) != [] for k in ("programs","stream_groups"))
                or type(data.get("streams")) is not list or len(data["streams"]) != 1):
            raise ValueError()
        stream = data["streams"][0]
        if (type(stream) is not dict or set(stream) != {"codec_type","duration"}
                or stream["codec_type"] != "video" or type(stream["duration"]) is not str
                or not _DURATION.fullmatch(stream["duration"])):
            raise ValueError()
        duration = int((Decimal(stream["duration"]) * 1000).to_integral_value(rounding=ROUND_HALF_UP))
        if not _ms(duration) or duration == 0:
            raise ValueError()
    except (ValueError, RecursionError) as exc:
        raise ValueError("NATIVE_OBSERVATION_INVALID") from exc
    return {"sha256":hashlib.sha256(artifact).hexdigest(),
            "probe_stdout_sha256":hashlib.sha256(stdout).hexdigest(), "duration_ms":duration}


def _valid(row):
    return (type(row) is dict and set(row) == _FIELDS and _hash(row["sha256"])
            and _hash(row["probe_stdout_sha256"]) and _ms(row["duration_ms"])
            and row["duration_ms"] > 0)


def evaluate_media(oracle, events, outputs, observations, *, complete, duration_tolerance_ms):
    """Recompute accounting in the same call; do not accept a supplied verdict."""
    valid_map = (type(observations) is dict and len(observations) <= _LIMIT
                 and all(_id(k) and _valid(v) for k,v in observations.items()))
    verified = observations if valid_map else {}
    report = evaluate(oracle, events, outputs,
                      {k:v["sha256"] for k,v in verified.items()}, complete=complete)
    report["scope"] = "PROCESSING_MANIFEST_AND_NATIVE_DURATION"
    report["native_duration_verified_count"] = 0
    tolerance_ok = _ms(duration_tolerance_ms)
    if not valid_map:
        report["blockers"].append({"code":"NATIVE_OBSERVATIONS_INVALID"})
    if not tolerance_ok:
        report["blockers"].append({"code":"NATIVE_DURATION_TOLERANCE_INVALID"})
    if report["status"] == "PASS" and tolerance_ok:
        for row in sorted(outputs, key=lambda x:x["output_id"]):
            output_id = row["output_id"]
            obs = verified[output_id]
            expected = row["end_ms"] - row["start_ms"]
            if abs(expected - obs["duration_ms"]) > duration_tolerance_ms:
                report["findings"].append({"code":"VIDEO_DURATION_MISMATCH","output_id":output_id,
                    "input_id":row["input_id"],"expected_ms":expected,"observed_ms":obs["duration_ms"],
                    "probe_stdout_sha256":obs["probe_stdout_sha256"]})
            else:
                report["native_duration_verified_count"] += 1
    report["status"] = "FAIL" if report["findings"] else "BLOCKED" if report["blockers"] else "PASS"
    return report
