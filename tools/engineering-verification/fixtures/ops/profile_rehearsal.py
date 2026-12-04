"""No-target rehearsal: native synthetic observations and an independent roll-up."""
import json
from test_preview_witness import observe, verify
from test_restore_oracle import SnapshotTest, independent_restore_check, OracleBlocked

MODES = {
    "clean": (False, False, False),
    "late-row": (True, False, False),
    "misrouted": (False, True, False),
    "missing-preview": (False, False, True),
    "restore-fail-and-preview-missing": (True, False, True),
}


def collect(mode):
    bad_restore, bad_preview, missing_preview = MODES[mode]
    case = SnapshotTest()
    case.setUp()
    try:
        # Supply matching bytes for the wrong source so only semantic validation
        # can detect the later row, not just a mismatched binary hash.
        if bad_restore:
            from test_restore_oracle import sha
            source, digest = case.source, sha(case.source)
        else:
            source, digest = case.restored, case.expected_sha
        try:
            independent_restore_check(source, digest)
            restore = "PASS"
        except OracleBlocked as exc:
            if str(exc) != "SNAPSHOT_ORACLE_MISMATCH":
                raise
            restore = "FAIL"
        result = {"restore": restore}
        if not missing_preview:
            try:
                verify(observe("preview", "sandbox-fixture", wiring_fault=bad_preview), should_route=True)
                result["preview"] = "PASS"
            except ValueError as exc:
                if str(exc) != "ISOLATION_WITNESS_OBSERVED_WRONG_SINK":
                    raise
                result["preview"] = "FAIL"
        return result
    finally:
        case.doCleanups()


def adjudicate(observations):
    ids = {"restore", "preview"}
    if type(observations) is not dict or observations.keys() - ids:
        raise ValueError("UNEXPECTED_OBSERVATION")
    if any(type(v) is not str or v not in {"PASS", "FAIL", "BLOCKED"} for v in observations.values()):
        raise ValueError("INVALID_FIXTURE_VERDICT")
    complete = set(observations) == ids and "BLOCKED" not in observations.values()
    if not complete:
        fixture_status = "FIXTURE_BLOCKED"
    elif "FAIL" in observations.values():
        fixture_status = "FIXTURE_FAIL"
    else:
        fixture_status = "FIXTURE_PASS"
    return {"fixture_result": fixture_status,
            "observed_failures": sorted(k for k,v in observations.items() if v == "FAIL"),
            "blocked": sorted(k for k in ids if observations.get(k) in {None,"BLOCKED"}),
            "target_status": "NOT_TESTED", "release_authorized": False,
            "coverage_credit": 0}


def baseline():
    return {"schema_version": 1, "scope": "SYNTHETIC_NATIVE_REHEARSAL_ONLY",
            "cases": {mode: adjudicate(collect(mode)) for mode in MODES}}


if __name__ == "__main__":
    print(json.dumps(baseline(), sort_keys=True, separators=(",", ":")))
