import hashlib
import json
from pathlib import Path
import subprocess
import tempfile
import unittest

from planning import plan_from_signed_git
from plan_store import PlanStore
from policy.plan import PlanBlocked
from policy.scope_approval import ApprovalBlocked, verify_scope_approval


_NOW = 2_000
_PREFIX = b"engineering-verification/scope-approval/v1\x00"
_KEY_PREFIX = bytes.fromhex("302a300506032b6570032100")


class ScopeApprovalTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        workspace = tempfile.TemporaryDirectory()
        cls.addClassCleanup(workspace.cleanup)
        cls.root = Path(workspace.name)
        cls.issuer = cls.root / "issuer.pem"
        cls.other_issuer = cls.root / "other-issuer.pem"
        for key in (cls.issuer, cls.other_issuer):
            subprocess.run(["openssl", "genpkey", "-algorithm", "ED25519", "-out", key], check=True)
        der = subprocess.check_output(["openssl", "pkey", "-in", cls.issuer, "-pubout", "-outform", "DER"])
        if len(der) != 44 or not der.startswith(_KEY_PREFIX):
            raise AssertionError("Unexpected Ed25519 public key format")
        cls.keyring = {"owner-1": der[len(_KEY_PREFIX):]}

    def setUp(self):
        self.workspace = tempfile.TemporaryDirectory()
        self.addCleanup(self.workspace.cleanup)
        self.repo = Path(self.workspace.name)
        self.git("init", "--quiet", "--object-format=sha1")
        (self.repo / "package.json").write_text('{"name":"local"}', encoding="utf-8")
        self.git("add", "package.json")
        self.git("-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid",
                 "commit", "--quiet", "-m", "fixture")
        check = {"mode": "manual", "critical": True, "required_evidence": ["review"]}
        self.policy = json.dumps({"version":"1","profile":"research","checks":{"review":check},
            "tiers":{"default":{"baseline":["review"],"capabilities":{"node":["review"]}}}},
            sort_keys=True).encode()
        self.approval = {"repository":"example/fixture","commit":self.git("rev-parse", "HEAD"),
            "tree":self.git("rev-parse", "HEAD^{tree}"),"approval_ref":"scope-1",
            "policy_sha256":hashlib.sha256(self.policy).hexdigest(),"scope":{".":["node"]},
            "profile":"research","risk_tier":"default"}
        self.receipt = {"schema_version":1, "key_id":"owner-1", "not_before":1_900,
                        "expires_at":2_100, "approval":self.approval}
        self.mirrors = {("example/fixture", "owner-1"): self.repo / ".git"}

    def git(self, *args):
        return subprocess.check_output(["git", "-C", self.repo, *args], text=True).strip()

    def payload(self):
        return json.dumps(self.receipt, sort_keys=True, separators=(",", ":")).encode()

    def sign(self, payload, key=None, prefix=_PREFIX):
        with tempfile.NamedTemporaryFile(dir=self.root) as message:
            message.write(prefix + payload)
            message.flush()
            return subprocess.check_output(["openssl", "pkeyutl", "-sign", "-rawin",
                                            "-inkey", key or self.issuer, "-in", message.name])

    def verify(self, payload=None, signature=None, *, now=_NOW, revoked=frozenset()):
        payload = self.payload() if payload is None else payload
        signature = self.sign(payload) if signature is None else signature
        return verify_scope_approval(payload, signature, self.keyring, revoked, now=now)

    def build(self, payload=None, signature=None):
        payload = self.payload() if payload is None else payload
        signature = self.sign(payload) if signature is None else signature
        return plan_from_signed_git(self.mirrors, self.policy, payload, signature,
                                    self.keyring, frozenset(), now=_NOW)

    def test_real_openssl_signature_and_plan_provenance(self):
        payload = self.payload()
        signed = self.verify(payload)
        self.assertEqual(signed.approval, self.approval)
        plan = json.loads(self.build(payload).payload)
        self.assertEqual(plan["approval_issuer"], "owner-1")
        self.assertEqual(plan["approval_sha256"], hashlib.sha256(payload).hexdigest())
        self.assertFalse(plan["execution_authorized"])
        self.assertFalse(plan["release_authorized"])

    def test_tampering_does_not_select_a_mirror(self):
        payload = self.payload()
        signature = self.sign(payload)
        self.mirrors.clear()
        with self.assertRaisesRegex(ApprovalBlocked, "INVALID_SIGNATURE"):
            self.build(payload.replace(b"example/fixture", b"example/another"), signature)

    def test_public_key_and_domain_are_pinned(self):
        payload = self.payload()
        for signature in (self.sign(payload, self.other_issuer),
                          self.sign(payload, prefix=b"engineering-verification/evidence/v1\x00")):
            with self.assertRaisesRegex(ApprovalBlocked, "INVALID_SIGNATURE"):
                self.verify(payload, signature)
        self.receipt["key_id"] = "unknown"
        with self.assertRaisesRegex(ApprovalBlocked, "UNTRUSTED_ISSUER"):
            self.verify()

    def test_expiration_and_revocation(self):
        self.verify(now=1_900)
        self.verify(now=2_099)
        for now in (1_899, 2_100):
            with self.subTest(now=now), self.assertRaisesRegex(ApprovalBlocked, "APPROVAL_OUTSIDE_WINDOW"):
                self.verify(now=now)
        with self.assertRaisesRegex(ApprovalBlocked, "REVOKED_APPROVAL"):
            self.verify(revoked={("owner-1", "scope-1")})

    def test_malformed_and_wrong_scope_signed_by_fixture_issuer(self):
        invalid = self.payload().replace(b'"schema_version":1', b'"schema_version":1,"schema_version":1')
        with self.assertRaisesRegex(ApprovalBlocked, "INVALID_APPROVAL_ENVELOPE"):
            self.verify(invalid)
        self.approval["url"] = "https://example.invalid/"
        with self.assertRaisesRegex(ApprovalBlocked, "INVALID_APPROVAL_ENVELOPE"):
            self.verify()
        del self.approval["url"]
        scope = self.approval["scope"]
        self.approval["scope"] = {"../outside": ["node"]}
        with self.assertRaisesRegex(ApprovalBlocked, "INVALID_APPROVAL_ENVELOPE"):
            self.verify()
        self.approval["scope"] = scope
        self.approval["policy_sha256"] = "0" * 64
        with self.assertRaisesRegex(PlanBlocked, "POLICY_MISMATCH"):
            self.build()

    def test_unknown_repository_requires_independent_mirror_mapping(self):
        self.approval["repository"] = "example/unmapped"
        with self.assertRaisesRegex(ApprovalBlocked, "UNAPPROVED_REPOSITORY"):
            self.build()

    def test_valid_key_without_repository_scope_cannot_select_its_mirror(self):
        self.mirrors = {("example/fixture", "other-owner"): self.repo / ".git"}
        with self.assertRaisesRegex(ApprovalBlocked, "UNAPPROVED_REPOSITORY"):
            self.build()

    def test_signed_submission_rechecks_approval_after_restart(self):
        database = self.repo / "drafts.sqlite3"
        payload = self.payload()
        signature = self.sign(payload)
        submitted = PlanStore(database).submit(
            "team", "request-1", self.mirrors, self.policy, payload, signature,
            self.keyring, frozenset(), now=_NOW,
        )
        reopened = PlanStore(database)
        self.assertEqual(reopened.get("team", "request-1"), submitted)
        with self.assertRaisesRegex(ApprovalBlocked, "REVOKED_APPROVAL"):
            reopened.submit("team", "request-1", self.mirrors, self.policy, payload,
                            signature, self.keyring, {("owner-1", "scope-1")}, now=_NOW)
        self.assertEqual(reopened.get("team", "request-1"), submitted)


if __name__ == "__main__":
    unittest.main()
