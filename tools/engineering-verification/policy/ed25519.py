"""Verify detached Ed25519 signatures using the local OpenSSL executable."""

from pathlib import Path
import subprocess
import tempfile

_ED25519_SPKI_PREFIX = bytes.fromhex("302a300506032b6570032100")

class SignatureBlocked(ValueError):
    """A stable denial from detached signature verification."""


def verify_signature(domain: bytes, payload: bytes, signature: bytes, public_key: bytes) -> None:
    if type(signature) is not bytes or len(signature) != 64:
        raise SignatureBlocked("INVALID_SIGNATURE")
    if type(public_key) is not bytes or len(public_key) != 32:
        raise SignatureBlocked("INVALID_TRUSTED_KEY")
    try:
        with tempfile.TemporaryDirectory(prefix="verification-signature-") as directory:
            base = Path(directory)
            message = base / "message"
            key = base / "issuer.der"
            sig = base / "signature"
            message.write_bytes(domain + payload)
            key.write_bytes(_ED25519_SPKI_PREFIX + public_key)
            sig.write_bytes(signature)
            result = subprocess.run(
                ["openssl", "pkeyutl", "-verify", "-rawin", "-pubin", "-keyform", "DER",
                 "-inkey", key, "-in", message, "-sigfile", sig],
                stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                env={"LC_ALL": "C"}, timeout=5, check=False,
            )
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise SignatureBlocked("SIGNATURE_VERIFIER_UNAVAILABLE") from exc
    if result.returncode != 0:
        raise SignatureBlocked("INVALID_SIGNATURE")
