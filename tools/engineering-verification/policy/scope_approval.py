"""Verify independently issued Ed25519 scope approvals for research plans."""

from collections.abc import Collection, Mapping
from dataclasses import dataclass
import hashlib
import json
from pathlib import Path
import re
import subprocess
import tempfile

from .plan import PlanBlocked, validate_approval_shape


_PREFIX = b"engineering-verification/scope-approval/v1\x00"
_ED25519_SPKI_PREFIX = bytes.fromhex("302a300506032b6570032100")
_ISSUER = re.compile(r"[a-z0-9][a-z0-9_.-]{0,63}")
_FIELDS = {"schema_version", "key_id", "not_before", "expires_at", "approval"}
_MAX_ENVELOPE_BYTES = 128 * 1024


class ApprovalBlocked(ValueError):
    """A stable, publishable denial from the approval verifier."""


@dataclass(frozen=True)
class VerifiedApproval:
    approval: dict
    issuer: str
    sha256: str


def _unique_pairs(pairs: list[tuple]) -> dict:
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ApprovalBlocked("INVALID_APPROVAL_ENVELOPE")
    return result


def _parse(payload: bytes) -> dict:
    error = "INVALID_APPROVAL_ENVELOPE"
    if type(payload) is not bytes or not 1 <= len(payload) <= _MAX_ENVELOPE_BYTES:
        raise ApprovalBlocked(error)
    try:
        envelope = json.loads(payload.decode("utf-8"), object_pairs_hook=_unique_pairs)
    except (ValueError, RecursionError) as exc:
        raise ApprovalBlocked(error) from exc
    if (type(envelope) is not dict or envelope.keys() != _FIELDS
            or type(envelope["schema_version"]) is not int or envelope["schema_version"] != 1
            or type(envelope["key_id"]) is not str or not _ISSUER.fullmatch(envelope["key_id"])
            or type(envelope["not_before"]) is not int or type(envelope["expires_at"]) is not int
            or not 0 <= envelope["not_before"] < envelope["expires_at"]):
        raise ApprovalBlocked(error)
    try:
        validate_approval_shape(envelope["approval"])
    except PlanBlocked as exc:
        raise ApprovalBlocked(error) from exc
    return envelope


def _verify_signature(payload: bytes, signature: bytes, public_key: bytes) -> None:
    if type(signature) is not bytes or len(signature) != 64:
        raise ApprovalBlocked("INVALID_SIGNATURE")
    if type(public_key) is not bytes or len(public_key) != 32:
        raise ApprovalBlocked("INVALID_TRUSTED_KEY")
    try:
        with tempfile.TemporaryDirectory(prefix="verification-scope-") as directory:
            base = Path(directory)
            message = base / "message"
            key = base / "issuer.der"
            sig = base / "signature"
            message.write_bytes(_PREFIX + payload)
            key.write_bytes(_ED25519_SPKI_PREFIX + public_key)
            sig.write_bytes(signature)
            result = subprocess.run(
                ["openssl", "pkeyutl", "-verify", "-rawin", "-pubin", "-keyform", "DER",
                 "-inkey", key, "-in", message, "-sigfile", sig],
                stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                env={"LC_ALL": "C"}, timeout=5, check=False,
            )
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise ApprovalBlocked("SIGNATURE_VERIFIER_UNAVAILABLE") from exc
    if result.returncode != 0:
        raise ApprovalBlocked("INVALID_SIGNATURE")


def verify_scope_approval(payload: bytes, signature: bytes,
                          public_keys: Mapping[str, bytes],
                          revoked: Collection[tuple[str, str]], *,
                          now: int) -> VerifiedApproval:
    """Verify exact approval bytes against the operator's public keyring.

    The epoch clock and revocations must come from the calling trust plane.
    Successful verification grants access to research planning only.
    """
    envelope = _parse(payload)
    issuer = envelope["key_id"]
    if issuer not in public_keys:
        raise ApprovalBlocked("UNTRUSTED_ISSUER")
    _verify_signature(payload, signature, public_keys[issuer])
    if type(now) is not int or now < 0:
        raise ApprovalBlocked("INVALID_APPROVAL_CLOCK")
    if not envelope["not_before"] <= now < envelope["expires_at"]:
        raise ApprovalBlocked("APPROVAL_OUTSIDE_WINDOW")
    approval = envelope["approval"]
    if (issuer, approval["approval_ref"]) in revoked:
        raise ApprovalBlocked("REVOKED_APPROVAL")
    return VerifiedApproval(approval, issuer, hashlib.sha256(payload).hexdigest())
