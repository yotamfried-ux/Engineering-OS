from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import unittest

from evidence_attestation import EvidenceBlocked, EvidenceLedger, verify_syntax_evidence


_PREFIX = b"engineering-verification/runner-evidence/v1\x00"
_ADAPTER = Path(__file__).parent / "fixture-syntax" / "syntax_adapter.py"


class EvidenceAttestationTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.workspace = Path(tmp.name)
        self.key = self.workspace / "observer.pem"
        subprocess.run(["openssl", "genpkey", "-algorithm", "ED25519", "-out", self.key], check=True)
        der = subprocess.check_output(["openssl", "pkey", "-in", self.key, "-pubout", "-outform", "DER"])
        self.keyring = {"observer-1": der[-32:]}
        self.ledger = EvidenceLedger(self.workspace / "evidence.sqlite3")
        self.source = b"raise RuntimeError('compile only')\n"
        self.record, self.artifact, self.expected = self.observe(self.source)

    def observe(self, source):
        snippet = """import json,runpy,sys
scan = runpy.run_path(sys.argv[1])['scan']
result = scan(sys.stdin.buffer.read())
print(json.dumps(result, separators=(',', ':'), sort_keys=True))
sys.exit({'PASS': 0, 'FAIL': 1}.get(result['status'], 2))
"""
        started_at = int(time.time())
        started_ns = time.monotonic_ns()
        observed = subprocess.run([sys.executable, "-IB", "-c", snippet, _ADAPTER],
                                  input=source, capture_output=True, timeout=3)
        elapsed_ms = (time.monotonic_ns() - started_ns) // 1_000_000
        finished_at = int(time.time())
        expected = {
            "tenant": "research", "run_id": "run-1", "job_id": "job-1", "check_id": ".:syntax",
            "attempt_id": "attempt-1", "repository": "example/fixture", "issuer": "observer-1",
            "commit_sha": "1"*40, "tree_sha": "2"*40, "policy_sha256": "3"*64,
            "plan_sha256": "4"*64, "environment_sha256": "5"*64,
            "tool_sha256": hashlib.sha256(Path(sys.executable).read_bytes()).hexdigest(),
            "adapter_sha256": hashlib.sha256(_ADAPTER.read_bytes()).hexdigest(),
            "source_sha256": hashlib.sha256(source).hexdigest(), "adapter_id": "python-syntax",
            "tool_version": sys.version.split()[0],
        }
        record = {"schema_version":1,"receipt_id":"receipt-1","binding":expected.copy(),
                  "started_at":started_at,"finished_at":finished_at,"elapsed_ms":elapsed_ms,
                  "exit_code":observed.returncode,"artifact_sha256":hashlib.sha256(observed.stdout).hexdigest()}
        return record, observed.stdout, expected

    def sign(self, payload, prefix=_PREFIX):
        with tempfile.NamedTemporaryFile(dir=self.workspace) as message:
            message.write(prefix+payload)
            message.flush()
            return subprocess.check_output(["openssl","pkeyutl","-sign","-rawin","-inkey",self.key,"-in",message.name])

    def payload(self):
        return json.dumps(self.record, sort_keys=True, separators=(",", ":")).encode()

    def verify(self, *, now=None, revoked=frozenset(), signature=None):
        data = self.payload()
        return verify_syntax_evidence(data, self.sign(data) if signature is None else signature,
                                      self.artifact, self.expected, self.keyring, revoked,
                                      self.ledger, now=self.record["finished_at"] if now is None else now)

    def test_real_compile_only_result_is_verified_and_bounded(self):
        verdict = self.verify()
        self.assertEqual(verdict["status"], "FIXTURE_PASS")
        self.assertFalse(verdict["release_authorized"])
        self.assertNotIn("compile only", str(verdict))

    def test_real_bad_syntax_is_verified_as_failure(self):
        self.record, self.artifact, self.expected = self.observe(b"def broken(:\n    pass\n")
        self.assertEqual(self.verify()["status"], "FIXTURE_FAIL")

    def test_changed_artifact_and_signed_false_green_do_not_consume(self):
        original = self.artifact
        self.artifact += b" "
        with self.assertRaisesRegex(EvidenceBlocked, "ARTIFACT_DIGEST_MISMATCH"):
            self.verify()
        self.artifact = original
        self.record["exit_code"] = 1
        with self.assertRaisesRegex(EvidenceBlocked, "ARTIFACT_CONTRACT"):
            self.verify()
        self.record["exit_code"] = 0
        self.assertEqual(self.verify()["status"], "FIXTURE_PASS")

    def test_valid_artifact_digest_with_skipped_or_duplicate_results(self):
        for artifact in (self.artifact.replace(b'"skipped":0', b'"skipped":1'),
                         self.artifact.replace(b'"skipped":0', b'"skipped":0,"skipped":0')):
            self.artifact = artifact
            self.record["artifact_sha256"] = hashlib.sha256(artifact).hexdigest()
            with self.assertRaisesRegex(EvidenceBlocked, "ARTIFACT_CONTRACT"):
                self.verify()

    def test_domain_time_revocation_and_exact_binding(self):
        with self.assertRaisesRegex(EvidenceBlocked, "INVALID_SIGNATURE"):
            self.verify(signature=self.sign(self.payload(), prefix=b"engineering-verification/scope-approval/v1\x00"))
        for now in (self.record["finished_at"] - 1, self.record["finished_at"] + 301):
            with self.assertRaisesRegex(EvidenceBlocked, "EVIDENCE_OUTSIDE_WINDOW"):
                self.verify(now=now)
        with self.assertRaisesRegex(EvidenceBlocked, "REVOKED_RECEIPT"):
            self.verify(revoked={("observer-1","receipt-1")})
        self.record["binding"]["plan_sha256"] = "6"*64
        with self.assertRaisesRegex(EvidenceBlocked, "EVIDENCE_BINDING_MISMATCH"):
            self.verify()

    def test_replay_persists_under_fresh_receipt_id(self):
        self.verify()
        self.ledger = EvidenceLedger(self.workspace / "evidence.sqlite3")
        with self.assertRaisesRegex(EvidenceBlocked, "EVIDENCE_REPLAY"):
            self.verify()
        self.record["receipt_id"] = "receipt-2"
        with self.assertRaisesRegex(EvidenceBlocked, "EVIDENCE_REPLAY"):
            self.verify()

    def test_concurrent_replay_only_accepts_once(self):
        signature = self.sign(self.payload())
        def verify(_):
            try:
                return self.verify(signature=signature)["status"]
            except EvidenceBlocked as error:
                return str(error)
        with ThreadPoolExecutor(max_workers=4) as executor:
            results = list(executor.map(verify, range(4)))
        self.assertEqual(sorted(results), ["EVIDENCE_REPLAY"]*3 + ["FIXTURE_PASS"])


if __name__ == "__main__":
    unittest.main()
