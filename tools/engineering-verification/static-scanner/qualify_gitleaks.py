"""Run actual Gitleaks on three known self-authored fixtures, then emit sanitized summary."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
from gitleaks_adapter import scan_fixture

CONFIG = """title = "EOS synthetic scanner controls"
[extend]
useDefault = true
[[rules]]
id = "eos-fixture-canary"
description = "Noncredential synthetic marker"
regex = '''EOS_TEST_CANARY_[A-Z0-9]{16}'''
"""
def main():
    binary = Path(sys.argv[1]).resolve(strict=True)
    out = Path(sys.argv[2])
    version = subprocess.check_output([str(binary), "version"], timeout=10, text=True).strip()
    if version.lstrip("v") != "8.30.1":
        raise SystemExit("unexpected scanner version")
    cases = [
        ("clean", b"hello world\n", "PASS", None),
        ("custom-canary", b"EOS_TEST_" + b"CANARY_" + b"A1B2C3D4E5F6G7H8\n", "FAIL", "eos-fixture-canary"),
        # Original RED control includes the upstream global stopword alphabet.
        ("documented-allowlist", b"github_token = " + b"gh" + b"p_" + b"0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ\n", "PASS", None),
        # Generated noncredential bytes; no actual token is requested or used.
        ("default-github-pattern", b"github_token = " + b"gh" + b"p_" + hashlib.sha256(b"EOS synthetic fixture only").hexdigest()[:36].encode() + b"\n", "FAIL", "github-pat"),
    ]
    rows = []
    for name, data, expected, expected_rule in cases:
        result = scan_fixture(binary, data, CONFIG)
        rows.append({"case": name, "expected": expected, "result": result,
                     "expected_rule": expected_rule,
                     "matched": result.get("status") == expected and (expected_rule is None or expected_rule in result.get("rule_ids", []))})
    payload = {"scope": "self-authored fixtures only", "tool": "gitleaks",
               "version": version, "binary_sha256": hashlib.sha256(binary.read_bytes()).hexdigest(),
               "revision": os.environ.get("GITHUB_SHA", "local"),
               "run_id": os.environ.get("GITHUB_RUN_ID", "local"),
               "cases": rows, "release_authorized": False,
               "passed": sum(row["matched"] for row in rows), "total": len(rows)}
    out.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps(payload, sort_keys=True))
    if not all(row["matched"] for row in rows):
        raise SystemExit("fixture controls failed")
if __name__ == "__main__":
    main()
