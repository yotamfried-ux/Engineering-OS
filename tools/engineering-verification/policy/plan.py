"""Compile deterministic research plans from trusted policy and scope inputs.

The calling service authenticates and authorizes the inputs before invoking
this module. This compiler has no credential, persistence or dispatch role.
"""

from dataclasses import dataclass
import hashlib
import json
import re


_TOKEN = re.compile(r"[a-z0-9][a-z0-9_.-]{0,63}")
_PART = re.compile(r"[A-Za-z0-9_-][A-Za-z0-9_.-]{0,127}")
_SHA1 = re.compile(r"[0-9a-f]{40}")
_SHA256 = re.compile(r"[0-9a-f]{64}")
_TARGET_FIELDS = {"repository", "commit", "tree"}
_APPROVAL_FIELDS = _TARGET_FIELDS | {
    "approval_ref", "policy_sha256", "profile", "risk_tier", "scope",
}
_OBSERVATION_FIELDS = _TARGET_FIELDS | {"complete", "scope"}


class PlanBlocked(ValueError):
    """A stable, safe reason for declining to compile a plan."""


@dataclass(frozen=True)
class CompiledPlan:
    payload: bytes
    sha256: str


def _matches(pattern: re.Pattern, value: object) -> bool:
    return isinstance(value, str) and pattern.fullmatch(value) is not None


def _object(value: object, fields: set, error: str) -> dict:
    if type(value) is not dict or value.keys() != fields:
        raise PlanBlocked(error)
    return value


def _tokens(value: object, error: str) -> list[str]:
    if (type(value) is not list or not 1 <= len(value) <= 64
            or not all(_matches(_TOKEN, entry) for entry in value)
            or len(set(value)) != len(value)):
        raise PlanBlocked(error)
    return sorted(value)


def _catalog(value: object, error: str, limit: int = 128) -> dict:
    if (type(value) is not dict or not 1 <= len(value) <= limit
            or not all(_matches(_TOKEN, name) for name in value)):
        raise PlanBlocked(error)
    return value


def _unique_pairs(pairs: list[tuple]) -> dict:
    value = dict(pairs)
    if len(value) != len(pairs):
        raise PlanBlocked("INVALID_POLICY")
    return value


def _policy(raw: bytes) -> tuple[dict, dict, dict]:
    error = "INVALID_POLICY"
    try:
        policy = json.loads(raw.decode("utf-8"), object_pairs_hook=_unique_pairs)
    except (ValueError, RecursionError) as exc:
        if isinstance(exc, PlanBlocked):
            raise
        raise PlanBlocked(error) from exc
    _object(policy, {"version", "profile", "checks", "tiers"}, error)
    if not all(_matches(_TOKEN, policy[k]) for k in ("version", "profile")):
        raise PlanBlocked(error)

    checks = {}
    for name, check in _catalog(policy["checks"], error).items():
        common = {"mode", "required_evidence", "critical"}
        if type(check) is not dict:
            raise PlanBlocked(error)
        mode = check.get("mode")
        fields = common | {"adapter", "adapter_sha256"} if mode == "native" else common
        _object(check, fields, error)
        if mode not in ("native", "manual", "external") or type(check["critical"]) is not bool:
            raise PlanBlocked(error)
        if mode == "native" and (not _matches(_TOKEN, check["adapter"])
                                 or not _matches(_SHA256, check["adapter_sha256"])):
            raise PlanBlocked(error)
        checks[name] = {**check, "required_evidence": _tokens(check["required_evidence"], error)}

    tiers = {}
    for name, tier in _catalog(policy["tiers"], error, limit=16).items():
        _object(tier, {"baseline", "capabilities"}, error)
        capabilities = _catalog(tier["capabilities"], error)
        baseline = _tokens(tier["baseline"], error)
        requirements = {cap: _tokens(ids, error) for cap, ids in capabilities.items()}
        if any(check_id not in checks for group in [baseline, *requirements.values()]
               for check_id in group):
            raise PlanBlocked(error)
        tiers[name] = baseline, requirements
    return policy, checks, tiers


def validate_policy(policy_bytes: bytes) -> None:
    """Check the complete operator-owned policy catalog before serving."""
    if type(policy_bytes) is not bytes or not 1 <= len(policy_bytes) <= 128 * 1024:
        raise PlanBlocked("INVALID_POLICY")
    _policy(policy_bytes)


def _safe_component(path: object) -> bool:
    if not isinstance(path, str) or len(path) > 512:
        return False
    return path == "." or all(_matches(_PART, part) for part in path.split("/"))


def _scope(value: object, capabilities: dict | None = None) -> dict:
    error = "INVALID_SCOPE"
    if type(value) is not dict or not 1 <= len(value) <= 64:
        raise PlanBlocked(error)
    components = {}
    for path, entries in value.items():
        if not _safe_component(path):
            raise PlanBlocked(error)
        names = _tokens(entries, error)
        if capabilities is not None and set(names).difference(capabilities):
            raise PlanBlocked(error)
        components[path] = names
    return components


def validate_approval_shape(approval: object) -> dict:
    """Validate structural claims and return the target identity."""
    _object(approval, _APPROVAL_FIELDS, "INVALID_APPROVAL")
    repository = approval["repository"]
    if (not _matches(_TOKEN, approval["approval_ref"])
            or not _matches(_TOKEN, approval["profile"])
            or not _matches(_TOKEN, approval["risk_tier"])
            or not _matches(_SHA256, approval["policy_sha256"])
            or not isinstance(repository, str)
            or len(repository) > 257
            or repository.count("/") != 1
            or not all(_matches(_PART, part) for part in repository.split("/"))
            or not _matches(_SHA1, approval["commit"])
            or not _matches(_SHA1, approval["tree"])):
        raise PlanBlocked("INVALID_APPROVAL")
    _scope(approval["scope"])
    return {key: approval[key] for key in _TARGET_FIELDS}


def compile_plan(policy_bytes: bytes, approval: dict, observed: dict, *,
                 inventory_sha256: str | None = None,
                 discovery_version: int | None = None,
                 approval_issuer: str | None = None,
                 approval_sha256: str | None = None) -> CompiledPlan:
    """Build an immutable, canonical plan for an exact approved inventory.

    Policy bytes come from a protected catalog. Approval and observed scope
    are distinct records from authorized services, outside the target checkout.
    """
    target = validate_approval_shape(approval)
    _object(observed, _OBSERVATION_FIELDS, "INVALID_OBSERVATION")
    if inventory_sha256 is not None or discovery_version is not None:
        if (not _matches(_SHA256, inventory_sha256)
                or type(discovery_version) is not int or discovery_version < 1):
            raise PlanBlocked("INVALID_DISCOVERY_BINDING")
    if approval_issuer is not None or approval_sha256 is not None:
        if not _matches(_TOKEN, approval_issuer) or not _matches(_SHA256, approval_sha256):
            raise PlanBlocked("INVALID_APPROVAL_BINDING")
    if observed["complete"] is not True:
        raise PlanBlocked("INCOMPLETE_SCOPE")
    if any(observed[key] != value for key, value in target.items()):
        raise PlanBlocked("TARGET_MISMATCH")
    if type(policy_bytes) is not bytes or not 1 <= len(policy_bytes) <= 128 * 1024:
        raise PlanBlocked("INVALID_POLICY")
    policy_hash = hashlib.sha256(policy_bytes).hexdigest()
    if approval["policy_sha256"] != policy_hash:
        raise PlanBlocked("POLICY_MISMATCH")

    policy, definitions, tiers = _policy(policy_bytes)
    risk_tier = approval["risk_tier"]
    if approval["profile"] != policy["profile"] or risk_tier not in tiers:
        raise PlanBlocked("UNSUPPORTED_PROFILE")
    baseline, requirements = tiers[risk_tier]
    scope = _scope(approval["scope"], requirements)
    if scope != _scope(observed["scope"], requirements):
        raise PlanBlocked("SCOPE_MISMATCH")

    checks = []
    for component, capabilities in sorted(scope.items()):
        required = set(baseline)
        for capability in capabilities:
            required.update(requirements[capability])
        for check_id in sorted(required):
            checks.append({
                "plan_check_id": f"{component}:{check_id}",
                "check_id": check_id,
                "component": component,
                "status": "NOT_TESTED",
                **definitions[check_id],
            })
    document = {
        "schema_version": 1,
        "target": target,
        "approval_ref": approval["approval_ref"],
        "policy_version": policy["version"],
        "policy_sha256": policy_hash,
        "profile": policy["profile"],
        "risk_tier": risk_tier,
        "scope": scope,
        "checks": checks,
        "decision": "NO_GO",
        "execution_authorized": False,
        "release_authorized": False,
    }
    if inventory_sha256 is not None:
        document["inventory_sha256"] = inventory_sha256
        document["discovery_version"] = discovery_version
    if approval_sha256 is not None:
        document["approval_issuer"] = approval_issuer
        document["approval_sha256"] = approval_sha256
    payload = json.dumps(document, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return CompiledPlan(payload, hashlib.sha256(payload).hexdigest())
