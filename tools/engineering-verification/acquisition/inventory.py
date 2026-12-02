"""Read immutable source metadata from an operator-controlled Git mirror."""

from dataclasses import dataclass
import hashlib
import json
from pathlib import Path
import re
import subprocess
import time
import tomllib


_SHA1 = re.compile(r"[0-9a-f]{40}\Z")
_REPOSITORY = re.compile(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+\Z")
_TREE_ENTRY = re.compile(rb"(40000|100644|100755) ([^\x00]+)\x00(.{20})", re.DOTALL)
_NPM_NAME = re.compile(
    r"(?:@[A-Z0-9][A-Z0-9._~-]*/)?[A-Z0-9][A-Z0-9._~-]*", re.IGNORECASE | re.ASCII,
)
_NPM_GROUPS = ("dependencies", "devDependencies", "optionalDependencies", "peerDependencies")
_PYTHON_DEPENDENCY = re.compile(r"\s*([A-Za-z0-9][A-Za-z0-9._-]*)(?=\s*(?:$|[<>=!~@;\[(]))")
_MANIFESTS = frozenset({"package.json", "pyproject.toml", "Pipfile", "setup.cfg"})
_LOCKS = frozenset({"package-lock.json", "npm-shrinkwrap.json", "pnpm-lock.yaml",
                    "yarn.lock", "uv.lock", "poetry.lock", "Pipfile.lock"})
_MAX_OBJECT_BYTES = 2 * 1024 * 1024
_MAX_TREE_ENTRIES = 20_000
_MAX_TREE_DEPTH = 32
_MAX_METADATA_BYTES = 32 * 1024 * 1024


class InventoryError(ValueError):
    """A bounded, publishable reason for an incomplete inventory."""


@dataclass(frozen=True)
class Approval:
    """Exact identity from the caller's trusted approval plane."""

    repository: str
    commit: str
    tree: str


def _npm_metadata(data: bytes) -> dict:
    error = "INVALID_NPM_MANIFEST"

    def unique_object(pairs: list[tuple]) -> dict:
        obj = dict(pairs)
        if len(obj) != len(pairs):
            raise ValueError(error)
        return obj

    def reject_constant(_value: str) -> None:
        raise ValueError(error)

    try:
        manifest = json.loads(data.decode("utf-8"), object_pairs_hook=unique_object,
                              parse_constant=reject_constant)
    except (ValueError, RecursionError) as exc:
        raise InventoryError(error) from exc
    if type(manifest) is not dict:
        raise InventoryError(error)
    groups = {}
    for field in _NPM_GROUPS:
        if field not in manifest:
            continue
        group = manifest[field]
        if type(group) is not dict or any(
            not 1 <= len(name) <= 214 or not _NPM_NAME.fullmatch(name)
            or not isinstance(specifier, str) or not specifier.strip()
            for name, specifier in group.items()
        ):
            raise InventoryError(error)
        groups[field] = sorted(group)
    metadata = {"npm_dependencies": groups}
    if "workspaces" in manifest:
        metadata["declares_npm_workspaces"] = True
    return metadata


def _python_metadata(data: bytes) -> dict:
    error = "INVALID_PYTHON_MANIFEST"
    try:
        project = tomllib.loads(data.decode("utf-8")).get("project")
    except (ValueError, RecursionError) as exc:
        raise InventoryError(error) from exc
    if project is None:
        return {"python_dependencies_complete": False}
    if type(project) is not dict:
        raise InventoryError(error)
    dynamic = project.get("dynamic", [])
    if type(dynamic) is not list or any(type(key) is not str for key in dynamic):
        raise InventoryError(error)
    declared = project.get("dependencies", [])
    if type(declared) is not list:
        raise InventoryError(error)
    names = set()
    for requirement in declared:
        match = _PYTHON_DEPENDENCY.match(requirement) if isinstance(requirement, str) else None
        if not match:
            raise InventoryError(error)
        names.add(re.sub(r"[-_.]+", "-", match[1].lower()))
    return {"python_dependencies": sorted(names),
            "python_dependencies_complete": "dependencies" not in dynamic}


def inventory(git_dir: Path, approval: Approval) -> dict:
    """Verify the commit, every tree, and recognized manifest/lock bytes.

    The operator binds the local Git store to the approved repository. The
    inventory has no acquisition credentials or authorization/dispatch role.
    Npm dependency names come from committed bytes. Their specifiers and
    scripts are never returned or evaluated.
    """
    if (not _REPOSITORY.fullmatch(approval.repository)
            or not _SHA1.fullmatch(approval.commit)
            or not _SHA1.fullmatch(approval.tree)):
        raise InventoryError("INVALID_APPROVAL")
    command = [
        "git", "--no-replace-objects", "--no-lazy-fetch",
        "--git-dir", str(git_dir.resolve()), "cat-file",
    ]
    env = {"GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": "/dev/null",
           "GIT_TERMINAL_PROMPT": "0", "LC_ALL": "C"}
    deadline = time.monotonic() + 30
    metadata_bytes = 0
    entry_count = 0
    paths = []
    manifests = {}
    components = set()

    def git(*args: str) -> bytes:
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise InventoryError("GIT_TIMEOUT")
        try:
            return subprocess.run(command + list(args), check=True, timeout=remaining,
                                  env=env, stdin=subprocess.DEVNULL,
                                  stdout=subprocess.PIPE, stderr=subprocess.DEVNULL).stdout
        except subprocess.TimeoutExpired as error:
            raise InventoryError("GIT_TIMEOUT") from error
        except (OSError, subprocess.CalledProcessError) as error:
            raise InventoryError("OBJECT_UNAVAILABLE") from error

    def read_object(kind: str, oid: str) -> bytes:
        nonlocal metadata_bytes
        if git("-t", oid) != kind.encode("ascii") + b"\n":
            raise InventoryError("OBJECT_UNAVAILABLE")
        size = int(git("-s", oid))
        metadata_bytes += size
        if not 0 <= size <= _MAX_OBJECT_BYTES or metadata_bytes > _MAX_METADATA_BYTES:
            raise InventoryError("OBJECT_LIMIT")
        data = git(kind, oid)
        header = f"{kind} {len(data)}\0".encode("ascii")
        if len(data) != size or hashlib.sha1(header + data).hexdigest() != oid:
            raise InventoryError("OBJECT_MISMATCH")
        return data

    def walk(tree: str, prefix: str, depth: int) -> None:
        nonlocal entry_count
        if depth > _MAX_TREE_DEPTH:
            raise InventoryError("TREE_LIMIT")
        data = read_object("tree", tree)
        offset = 0
        names = set()
        while offset < len(data):
            match = _TREE_ENTRY.match(data, offset)
            if not match:
                raise InventoryError("UNSUPPORTED_TREE_ENTRY")
            mode, name_bytes, oid_bytes = match.groups()
            offset = match.end()
            entry_count += 1
            if entry_count > _MAX_TREE_ENTRIES:
                raise InventoryError("TREE_LIMIT")
            try:
                name = name_bytes.decode("utf-8")
            except UnicodeDecodeError as error:
                raise InventoryError("UNSUPPORTED_PATH") from error
            if (name in {".", ".."} or name.casefold() in names
                    or name.casefold() == ".git" or "/" in name or "\\" in name
                    or not name.isprintable() or name.rstrip(" .") != name):
                raise InventoryError("UNSUPPORTED_PATH")
            names.add(name.casefold())
            oid = oid_bytes.hex()
            path = f"{prefix}/{name}" if prefix else name
            if mode == b"40000":
                walk(oid, path, depth + 1)
                continue
            paths.append(path)
            if name in _MANIFESTS or name in _LOCKS or name == "requirements.txt":
                blob = read_object("blob", oid)
                metadata = {"blob": oid, "size": len(blob),
                            "sha256": hashlib.sha256(blob).hexdigest()}
                if name == "package.json":
                    metadata.update(_npm_metadata(blob))
                elif name == "pyproject.toml":
                    metadata.update(_python_metadata(blob))
                manifests[path] = metadata
                if name in _MANIFESTS or name == "requirements.txt":
                    components.add(prefix or ".")

    commit = read_object("commit", approval.commit)
    if commit.split(b"\n", 1)[0] != f"tree {approval.tree}".encode("ascii"):
        raise InventoryError("TREE_MISMATCH")
    walk(approval.tree, "", 0)
    return {
        "schema_version": 1,
        "repository": approval.repository,
        "commit": approval.commit,
        "tree": approval.tree,
        "file_count": len(paths),
        "paths": sorted(paths),
        "manifests": manifests,
        "components": sorted(components),
        "execution_authorized": False,
        "release_authorized": False,
    }
