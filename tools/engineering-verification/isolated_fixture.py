"""Observe and attest two fixed, self-authored CPython compile-only controls."""

import base64
import hashlib
import json
import os
import re
from pathlib import Path
import selectors
import shutil
import signal
import subprocess
import tempfile
import time
import uuid

from evidence_attestation import EvidenceLedger, verify_syntax_evidence


_IMAGE = "mcr.microsoft.com/playwright/python@sha256:3de745b23fc4b33fccbcb3f592ee52dd5c80ce79f19f839c825ce23364e403c1"
_DOMAIN = b"engineering-verification/runner-evidence/v1\x00"
_ROOT = Path(__file__).resolve().parent
_ADAPTER = _ROOT / "fixture-syntax" / "syntax_adapter.py"
_WORKER = _ROOT / "runner-boundary" / "compile_fixture_worker.py"
_CONTROL = {
    "clean": (b"raise RuntimeError('compile only, never execute')\n", 0),
    "syntax-error": (b"def broken(:\n    pass\n", 1),
}
_OPTIONS = (
    "--pull=never", "--init", "--network", "none", "--user", "pwuser", "--cap-drop", "ALL",
    "--security-opt", "no-new-privileges", "--read-only", "--memory", "2g", "--cpus", "2",
    "--pids-limit", "256", "--tmpfs", "/tmp:rw,noexec,nosuid,nodev,size=64m",
    "--env", "HOME=/tmp", "--env", "PYTHONDONTWRITEBYTECODE=1",
)
_ENV = {"LC_ALL": "C", "PATH": os.defpath}


class ObservationBlocked(RuntimeError):
    """A safe failure reason for the isolated fixture."""


def _canonical(value: object) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":")).encode("utf-8")


def _sha(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def bounded_stdout(command: list, *, timeout: float, byte_limit: int,
                   process_group: bool = False) -> tuple[bytes, int]:
    """Read an attached process under a common deadline and an enforced byte cap."""
    deadline = time.monotonic() + timeout
    output = bytearray()
    with subprocess.Popen(command, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                          stderr=subprocess.DEVNULL, env=_ENV, start_new_session=process_group) as process:
        completed = False
        try:
            with selectors.DefaultSelector() as selector:
                selector.register(process.stdout, selectors.EVENT_READ)
                while True:
                    remaining = deadline - time.monotonic()
                    if remaining <= 0 or not selector.select(remaining):
                        raise ObservationBlocked("ATTACH_TIMEOUT")
                    chunk = os.read(process.stdout.fileno(), byte_limit + 1 - len(output))
                    if not chunk:
                        break
                    output.extend(chunk)
                    if len(output) > byte_limit:
                        raise ObservationBlocked("OUTPUT_LIMIT")
            status = process.wait(timeout=max(0, deadline - time.monotonic()))
            completed = True
            return bytes(output), status
        except subprocess.TimeoutExpired as exc:
            raise ObservationBlocked("ATTACH_TIMEOUT") from exc
        finally:
            if process_group and not completed:
                try:
                    os.killpg(process.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
            elif process.poll() is None:
                process.kill()


def _command(argv: list, *, allow_failure: bool = False, timeout: int = 10) -> bytes:
    try:
        result = subprocess.run(argv, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                stderr=subprocess.DEVNULL, env=_ENV, timeout=timeout)
    except subprocess.TimeoutExpired as exc:
        raise ObservationBlocked("FIXTURE_HOST_COMMAND_TIMEOUT") from exc
    if result.returncode and not allow_failure:
        raise ObservationBlocked("FIXTURE_HOST_COMMAND_FAILED")
    return result.stdout


def _inspect(docker: list, name: str) -> dict:
    return json.loads(_command([*docker, "container", "inspect", name]))[0]


def _assert_configuration(info: dict, stage: Path, image_id: str) -> dict:
    host = info["HostConfig"]
    config = info["Config"]
    mounts = info["Mounts"]
    observed = {
        "pinned_image": info["Image"] == image_id,
        "nonroot_user": config["User"] == "pwuser",
        "network_disabled": host["NetworkMode"] == "none",
        "read_only_root": host["ReadonlyRootfs"] is True,
        "not_privileged": host["Privileged"] is False,
        "capabilities_dropped": host["CapDrop"] == ["ALL"],
        "no_new_privileges": any(x.startswith("no-new-privileges") for x in host["SecurityOpt"]),
        "resource_limits_configured": (host["Memory"], host["NanoCpus"], host["PidsLimit"]) ==
                                      (2_147_483_648, 2_000_000_000, 256),
        "only_fixture_bind": len(mounts) == 1 and mounts[0]["Type"] == "bind" and
                             mounts[0]["Destination"] == "/fixture" and
                             mounts[0]["Source"] == str(stage) and mounts[0]["RW"] is False,
    }
    if not all(observed.values()):
        raise ObservationBlocked("PROFILE_CHECK_FAILED")
    return observed


def _observe(docker: list, source: bytes, image_id: str) -> tuple[dict, bytes]:
    name = "eos-compile-" + uuid.uuid4().hex
    with tempfile.TemporaryDirectory(prefix="eos-compile-input-") as directory:
        stage = Path(directory).resolve()
        stage.chmod(0o755)
        for filename, contents in (("source.py", source), (_ADAPTER.name, _ADAPTER.read_bytes()),
                                   (_WORKER.name, _WORKER.read_bytes())):
            item = stage / filename
            item.write_bytes(contents)
            item.chmod(0o644)
        try:
            _command([*docker, "container", "create", "--name", name, *_OPTIONS, "--mount",
                      f"type=bind,source={stage},target=/fixture,readonly", _IMAGE,
                      "python", "-B", "/fixture/compile_fixture_worker.py"], timeout=60)
            host = _assert_configuration(_inspect(docker, name), stage, image_id)
            started_at, started_ns = int(time.time()), time.monotonic_ns()
            raw, exit_code = bounded_stdout([*docker, "container", "start", "-a", name],
                                            timeout=12, byte_limit=16_384)
            elapsed_ms = (time.monotonic_ns() - started_ns) // 1_000_000
            finished_at = int(time.time())
            state = _inspect(docker, name)["State"]
            if state["Running"] or state["ExitCode"] != exit_code or state["OOMKilled"]:
                raise ObservationBlocked("EXIT_OBSERVATION_MISMATCH")
        finally:
            _command([*docker, "container", "rm", "-f", name], allow_failure=True)
            if _command([*docker, "container", "ls", "-aq", "--filter", f"name=^/?{name}$"]).strip():
                raise ObservationBlocked("CONTAINER_CLEANUP_FAILED")
    metadata, sep, artifact = raw.partition(b"\n")
    if not sep or not artifact:
        raise ObservationBlocked("WORKER_OUTPUT_INVALID")
    worker = json.loads(metadata)
    controls = {key: worker[key] for key in ("nonroot", "loopback_only", "no_new_privileges",
                                             "no_effective_capabilities", "daemon_socket_absent")}
    if not all(value is True for value in controls.values()):
        raise ObservationBlocked("WORKER_BOUNDARY_FAILED")
    return {"host": host, "worker": controls, "tool_sha256": worker["tool_sha256"],
            "tool_version": worker["tool_version"], "elapsed_ms": elapsed_ms,
            "started_at": started_at, "finished_at": finished_at, "exit_code": exit_code,
            "container_removed": True}, artifact


def _attest(observer_key: Path, payload: bytes) -> bytes:
    path = observer_key.with_name("receipt-message")
    path.write_bytes(_DOMAIN + payload)
    return _command(["openssl", "pkeyutl", "-sign", "-rawin", "-inkey", observer_key, "-in", path])


def run_fixture(*, run_id: str | None = None, tenant: str = 'research') -> dict:
    if run_id is not None and (type(run_id) is not str or not re.fullmatch(r'dispatch-[a-f0-9]{48}',run_id)):
        raise ObservationBlocked('INVALID_DISPATCH_RUN')
    if type(tenant) is not str or not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.-]{0,127}',tenant):
        raise ObservationBlocked('INVALID_DISPATCH_TENANT')
    executable = shutil.which("docker")
    if executable is None:
        raise ObservationBlocked("DOCKER_CLIENT_UNAVAILABLE")
    docker = [executable, "--host", "unix:///var/run/docker.sock"]
    image = json.loads(_command([*docker, "image", "inspect", _IMAGE]))[0]
    if _IMAGE not in image["RepoDigests"]:
        raise ObservationBlocked("IMAGE_DIGEST_MISMATCH")
    revision = _command(["git", "-C", _ROOT, "rev-parse", "HEAD"]).decode().strip()
    tree = _command(["git", "-C", _ROOT, "rev-parse", "HEAD^{tree}"]).decode().strip()
    run_id = run_id or "compile-fixture-" + uuid.uuid4().hex
    results = []
    with tempfile.TemporaryDirectory(prefix="eos-private-observer-") as directory:
        key = Path(directory) / "observer.pem"
        _command(["openssl", "genpkey", "-algorithm", "ED25519", "-out", key])
        image_binding = {"manifest": _IMAGE, "image_id": image["Id"], "options": list(_OPTIONS)}
        public_key = _command(["openssl", "pkey", "-in", key, "-pubout", "-outform", "DER"])[-32:]
        ledger = EvidenceLedger(key.with_name("evidence.sqlite3"))
        for case, (source, expected_exit) in _CONTROL.items():
            observed, artifact = _observe(docker, source, image["Id"])
            if observed["exit_code"] != expected_exit:
                raise ObservationBlocked("UNEXPECTED_CONTROL_EXIT")
            binding = {
                "tenant": tenant, "run_id": run_id, "job_id": f"job-{case}",
                "check_id": f".:syntax-{case}", "attempt_id": "attempt-1",
                "repository": "yotamfried-ux/Engineering-OS", "issuer": "fixture-observer",
                "commit_sha": revision, "tree_sha": tree,
                "policy_sha256": _sha(_canonical(list(_OPTIONS))),
                "plan_sha256": _sha(_canonical({"case": case, "source_sha256": _sha(source),
                                                  "expected_exit": expected_exit})),
                "environment_sha256": _sha(_canonical(image_binding | {
                    "host": observed["host"], "worker": observed["worker"],
                    "container_removed": observed["container_removed"],
                })),
                "tool_sha256": observed["tool_sha256"], "tool_version": observed["tool_version"],
                "adapter_sha256": _sha(_ADAPTER.read_bytes()), "adapter_id": "python-syntax",
                "source_sha256": _sha(source),
            }
            receipt = _canonical({"schema_version": 1, "receipt_id": f"{run_id}-{case}", "binding": binding,
                                  "artifact_sha256": _sha(artifact), **{
                                      key: observed[key] for key in
                                      ("started_at", "finished_at", "elapsed_ms", "exit_code")
                                  }})
            signature = _attest(key, receipt)
            verified_at = int(time.time())
            verified = verify_syntax_evidence(receipt, signature, artifact, binding,
                                              {"fixture-observer": public_key}, frozenset(), ledger,
                                              now=verified_at)
            proof = {name: base64.b64encode(data).decode("ascii") for name, data in
                     (("receipt", receipt), ("signature", signature), ("artifact", artifact))}
            results.append({"case": case, **observed, **verified, "binding": binding,
                            "proof": proof, "verified_at": verified_at})
    return {"revision": revision, "image": image_binding, "run_id": run_id, "cases": results,
            "fixture_observer_public_key": public_key.hex(),
            "scope": "self-authored isolated compile fixture", "release_authorized": False}


if __name__ == "__main__":
    print(json.dumps(run_fixture(), sort_keys=True))
