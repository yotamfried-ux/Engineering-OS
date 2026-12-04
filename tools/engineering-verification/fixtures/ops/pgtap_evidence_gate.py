"""Strict pg_prove/Supabase fixture evidence gate; never runs a database."""
import re


class EvidenceBlocked(ValueError):
    pass


COUNT = re.compile(r"^Files=(\d+), Tests=(\d+)(?:, .*)?$", re.MULTILINE)
RESULT = re.compile(r"^Result:\s*([A-Z]+)\s*$", re.MULTILINE)
FAILED = re.compile(r"^\s*not ok\b|Bail out!|\b(?:Dubious|Parse errors|No plan found)\b|#\s*(?:SKIP|TODO)\b", re.MULTILINE | re.IGNORECASE)


def admit(exit_code, log, *, expected_files, expected_tests):
    """Trusted launcher status and independently frozen exact totals are both mandatory."""
    if type(exit_code) is not int or exit_code != 0:
        raise EvidenceBlocked("PGTAP_EXIT_NOT_SUCCESSFUL")
    if (type(expected_files) is not int or type(expected_tests) is not int
            or not 0 < expected_files <= expected_tests):
        raise EvidenceBlocked("PGTAP_EXPECTATIONS_NOT_FROZEN")
    if type(log) is not str or not 0 < len(log) <= 2_000_000:
        raise EvidenceBlocked("PGTAP_LOG_UNAVAILABLE")
    log = log.replace("\r\n", "\n")
    totals = COUNT.findall(log)
    if (len(totals) != 1 or any(len(n) > 9 for n in totals[0])
            or tuple(map(int, totals[0])) != (expected_files, expected_tests)):
        raise EvidenceBlocked("PGTAP_INCOMPLETE_COUNTS")
    if RESULT.findall(log) != ["PASS"] or FAILED.search(log):
        raise EvidenceBlocked("PGTAP_FAILURE_OR_AMBIGUITY")
    return {"evidence": "PGTAP_SUMMARY_COMPLETE", "files": expected_files,
            "tests": expected_tests, "release_authorized": False}
