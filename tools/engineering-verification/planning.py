"""Connect verified source inventory to the research policy compiler."""

from collections.abc import Collection, Mapping
from dataclasses import dataclass
import hashlib
import json
from pathlib import Path, PurePosixPath

from acquisition.inventory import Approval, inventory
from policy.plan import CompiledPlan, compile_plan, validate_approval_shape
from policy.scope_approval import ApprovalBlocked, VerifiedApproval, verify_scope_approval


_DISCOVERY_VERSION = 1
_TARGET_FIELDS = ("repository", "commit", "tree")
_NPM_SUPABASE = {"@supabase/supabase-js", "@supabase/ssr", "supabase"}
_NPM_CAPABILITIES = {
    "web": {"next", "react", "react-dom"},
    "api": {"express", "fastify", "koa", "@nestjs/core"},
    "database": {"pg", "postgres"} | _NPM_SUPABASE,
    "supabase": _NPM_SUPABASE,
    "payments": {"stripe", "@stripe/stripe-js", "@stripe/react-stripe-js"},
}
_PYTHON_CAPABILITIES = {
    "api": {"fastapi", "flask", "django", "starlette"},
    "database": {"psycopg", "psycopg2", "psycopg2-binary", "asyncpg", "supabase"},
    "supabase": {"supabase"},
    "payments": {"stripe"},
}
_NPM_OTHER_DATASTORES = {"mysql", "mysql2", "mongodb", "mongoose", "better-sqlite3", "sqlite3"}
_PYTHON_OTHER_DATASTORES = {"pymysql", "pymongo", "mysqlclient"}
_NPM_OTHER_PLATFORMS = {"electron", "expo", "react-native", "@capacitor/core"}
_OTHER_ECOSYSTEMS = {"go.mod", "Cargo.toml", "pom.xml", "build.gradle",
                     "build.gradle.kts", "Podfile", "Package.swift", "pubspec.yaml",
                     "composer.json", "Gemfile"}
_WORKSPACE_FILES = {"pnpm-workspace.yaml", "lerna.json", "rush.json"}
_CONTAINER_FILES = {"Dockerfile", "Containerfile", "compose.yaml", "compose.yml",
                    "docker-compose.yaml", "docker-compose.yml"}
_NEXT_ROUTE_EXTENSIONS = {".js", ".jsx", ".ts", ".tsx"}


@dataclass(frozen=True)
class Discovery:
    observation: dict
    inventory_sha256: str
    blockers: tuple[dict, ...]

    @property
    def complete(self) -> bool:
        return self.observation["complete"]

    @property
    def scope(self) -> dict[str, list[str]]:
        return self.observation["scope"]


def _directory(path: str) -> str:
    return path.rpartition("/")[0] or "."


def _component_for(path: str, components: dict) -> str | None:
    parent = _directory(path)
    while parent != "." and parent not in components:
        parent = _directory(parent)
    return parent if parent in components else None


def _next_route(path: PurePosixPath) -> bool:
    parts = path.parts[1:] if path.parts[0] == "src" else path.parts
    return (path.suffix in _NEXT_ROUTE_EXTENSIONS
            and ((len(parts) > 2 and parts[:2] == ("pages", "api"))
                 or (len(parts) > 1 and parts[0] == "app" and path.stem == "route")))


def _observe_dependencies(scope: set, packages: set, capabilities: dict) -> None:
    scope.update(capability for capability, markers in capabilities.items() if markers & packages)


def discover_scope(source_inventory: dict) -> Discovery:
    """Classify bounded metadata from the trusted inventory function.

    Completeness covers this discovery revision's observational rules. The
    independently approved scope remains mandatory. No capability is qualified.
    """
    scope = {root: set() for root in source_inventory["components"]}
    next_roots = set()
    blockers = []

    def block(code: str, path: str) -> None:
        blockers.append({"code": code, "path": path})

    for path, metadata in sorted(source_inventory["manifests"].items()):
        root = _directory(path)
        filename = PurePosixPath(path).name
        if filename == "package.json":
            scope[root].add("node")
            packages = {name for names in metadata["npm_dependencies"].values() for name in names}
            _observe_dependencies(scope[root], packages, _NPM_CAPABILITIES)
            if "next" in packages:
                next_roots.add(root)
            if packages & _NPM_OTHER_DATASTORES:
                block("UNSUPPORTED_DATASTORE", path)
            if packages & _NPM_OTHER_PLATFORMS:
                block("UNSUPPORTED_ECOSYSTEM", path)
            if metadata.get("declares_npm_workspaces"):
                block("UNRESOLVED_WORKSPACE", path)
        elif filename == "pyproject.toml":
            scope[root].add("python")
            packages = set(metadata.get("python_dependencies", ()))
            _observe_dependencies(scope[root], packages, _PYTHON_CAPABILITIES)
            if packages & _PYTHON_OTHER_DATASTORES:
                block("UNSUPPORTED_DATASTORE", path)
            if not metadata["python_dependencies_complete"]:
                block("UNRESOLVED_PYTHON_DEPENDENCIES", path)
        elif filename in ("requirements.txt", "setup.cfg", "Pipfile"):
            block("UNRESOLVED_PYTHON_DEPENDENCIES", path)

    for path in source_inventory["paths"]:
        filename = PurePosixPath(path).name
        if (filename in _OTHER_ECOSYSTEMS or filename == "project.pbxproj"
                or filename.endswith((".csproj", ".fsproj", ".tf"))):
            block("UNSUPPORTED_ECOSYSTEM", path)
        elif filename in _WORKSPACE_FILES:
            block("UNRESOLVED_WORKSPACE", path)

        root = _component_for(path, scope)
        parts = PurePosixPath(path).parts
        is_supabase = (parts[-2:] == ("supabase", "config.toml")
                       or parts[-3:-1] == ("supabase", "migrations") and filename.endswith(".sql"))
        if root is None:
            if is_supabase or filename in _CONTAINER_FILES:
                block("UNOWNED_SURFACE", path)
            continue
        if is_supabase:
            scope[root].update(("database", "supabase"))
        if filename in _CONTAINER_FILES:
            scope[root].add("container")
        if root in next_roots:
            relative = PurePosixPath(path).relative_to(root)
            if _next_route(relative):
                scope[root].add("api")

    if not scope:
        block("NO_COMPONENTS", ".")
    canonical_scope = {root: sorted(caps) for root, caps in scope.items()}
    observation = {field: source_inventory[field] for field in _TARGET_FIELDS}
    observation.update(complete=not blockers, scope=canonical_scope)
    data = json.dumps(source_inventory, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return Discovery(observation, hashlib.sha256(data).hexdigest(), tuple(blockers))


def _plan_from_git(git_dir: Path, policy_bytes: bytes, approval: dict,
                   proof: VerifiedApproval | None) -> CompiledPlan:
    identity = Approval(**validate_approval_shape(approval))
    report = discover_scope(inventory(git_dir, identity))
    return compile_plan(policy_bytes, approval, report.observation,
                        inventory_sha256=report.inventory_sha256,
                        discovery_version=_DISCOVERY_VERSION,
                        approval_issuer=proof.issuer if proof else None,
                        approval_sha256=proof.sha256 if proof else None)


def plan_from_git(git_dir: Path, policy_bytes: bytes, approval: dict) -> CompiledPlan:
    """Draft a research plan from an already trusted mirror and approval."""
    return _plan_from_git(git_dir, policy_bytes, approval, None)


def plan_from_signed_git(mirrors: Mapping[tuple[str, str], Path], policy_bytes: bytes,
                         payload: bytes, signature: bytes, public_keys: Mapping[str, bytes],
                         revoked: Collection[tuple[str, str]], *, now: int) -> CompiledPlan:
    """Verify scope approval before selecting a repository from the trusted mapping."""
    proof = verify_scope_approval(payload, signature, public_keys, revoked, now=now)
    mirror = mirrors.get((proof.approval["repository"], proof.issuer))
    if mirror is None:
        raise ApprovalBlocked("UNAPPROVED_REPOSITORY")
    return _plan_from_git(mirror, policy_bytes, proof.approval, proof)
