"""Fixture-only Gitleaks result contract and bounded local scan.

No repository checkout input, no target execution, no release authorization.
The caller must supply a verified executable from the trusted CI installation.
"""
import hashlib
import json
import os
import re
from pathlib import Path
import subprocess
import tempfile

MAX_REPORT = 65536
LEAK_EXIT = 10


def normalize(exit_code, raw):
    result = {"status": "ERROR", "reason": "INVALID_REPORT",
              "findings": None, "release_authorized": False}
    if type(exit_code) is not int or exit_code not in (0, LEAK_EXIT):
        return dict(result, reason="TOOL_ERROR")
    if type(raw) is not bytes or not 0 < len(raw) <= MAX_REPORT:
        return result
    try:
        rows = json.loads(raw)
    except (ValueError, RecursionError):
        return result
    if not isinstance(rows, list) or any(
        type(x) is not dict or not isinstance(x.get("RuleID"), str)
        or re.fullmatch(r"[A-Za-z0-9_-]{1,128}", x["RuleID"]) is None or type(x.get("StartLine")) is not int
        or x["StartLine"] < 1 for x in rows
    ):
        return result
    if (exit_code == 0 and rows) or (exit_code == LEAK_EXIT and not rows):
        return dict(result, reason="EXIT_REPORT_MISMATCH")
    return dict(result, status="PASS" if not rows else "FAIL",
                reason="NO_FINDINGS" if not rows else "FINDINGS",
                findings=len(rows), rule_ids=sorted({x["RuleID"] for x in rows}),
                artifact_sha256=hashlib.sha256(raw).hexdigest())


def scan_fixture(binary, source, config):
    if type(source) is not bytes or not 0 < len(source) <= 4096:
        return {"status": "BLOCKED", "reason": "INPUT_LIMIT", "release_authorized": False}
    binary = str(Path(binary).resolve(strict=True))
    with tempfile.TemporaryDirectory(prefix="eos-scan-fixture-") as folder:
        root = Path(folder)
        data = root / "input"
        data.mkdir()
        (data / "example.txt").write_bytes(source)
        cfg = root / "fixture.toml"
        cfg.write_text(config, encoding="utf-8")
        report = root / "report.json"
        env = {"PATH": "/usr/bin:/bin", "HOME": folder, "TMPDIR": folder, "LANG": "C"}
        try:
            cp = subprocess.run([binary, "dir", str(data), "--config", str(cfg),
                                 "--report-format", "json", "--report-path", str(report),
                                 "--exit-code", str(LEAK_EXIT), "--redact=100", "--no-banner"],
                                cwd=folder, env=env, stdout=subprocess.DEVNULL,
                                stderr=subprocess.DEVNULL, timeout=15, check=False)
        except (subprocess.TimeoutExpired, OSError):
            return {"status": "ERROR", "reason": "TOOL_EXECUTION", "release_authorized": False}
        if not report.is_file() or report.is_symlink() or report.stat().st_size > MAX_REPORT:
            return {"status": "ERROR", "reason": "INVALID_REPORT", "release_authorized": False}
        with report.open("rb") as stream:
            raw = stream.read(MAX_REPORT + 1)
        result = normalize(cp.returncode, raw)
        result["source_sha256"] = hashlib.sha256(source).hexdigest()
        return result
