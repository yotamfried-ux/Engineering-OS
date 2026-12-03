"""Run a local research API with operator-owned startup configuration."""

import argparse
import json
import os
from pathlib import Path
import re
import stat
import sys
import time
from admitted_fixture import FixtureAdmissions, AdmissionBlocked
from collector_api import Collector, collector_api
from wsgiref.simple_server import WSGIRequestHandler, make_server

from plan_store import PlanStore, PlanStoreBlocked
from evidence_attestation import EvidenceBlocked, EvidenceLedger
from policy.plan import PlanBlocked, validate_policy
from research_api import Tenant, research_api


_LIMIT = 128 * 1024
_TENANT = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,127}")
_ISSUER = re.compile(r"[a-z0-9][a-z0-9_.-]{0,63}")
_DIGEST = re.compile(r"[0-9a-f]{64}")
_REPOSITORY = re.compile(r"[A-Za-z0-9_-][A-Za-z0-9_.-]{0,127}/[A-Za-z0-9_-][A-Za-z0-9_.-]{0,127}")
_POLICY_FILE = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,127}\.json")


class ConfigurationError(ValueError):
    pass


def _matches(pattern: re.Pattern, value: object) -> bool:
    return type(value) is str and pattern.fullmatch(value) is not None


def _object(value: object, fields: set) -> dict:
    if type(value) is not dict or value.keys() != fields:
        raise ConfigurationError("INVALID_CONFIGURATION")
    return value


def _pairs(pairs: list[tuple]) -> dict:
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ConfigurationError("INVALID_CONFIGURATION")
    return result


def _protected(info: os.stat_result, kind) -> None:
    if (not kind(info.st_mode) or info.st_mode & 0o022
            or info.st_uid not in (0, os.geteuid())):
        raise ConfigurationError("UNPROTECTED_PATH")


def _directory(path: Path) -> Path:
    directory = path.resolve(strict=True)
    _protected(directory.stat(), stat.S_ISDIR)
    return directory


def _read(path: Path) -> bytes:
    with os.fdopen(os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK), "rb") as source:
        _protected(os.fstat(source.fileno()), stat.S_ISREG)
        data = source.read(_LIMIT + 1)
    if not 1 <= len(data) <= _LIMIT:
        raise ConfigurationError("CONFIGURATION_SIZE")
    return data


def _mirrors(rows: object, keys: dict) -> dict:
    if type(rows) is not list or not rows:
        raise ConfigurationError("INVALID_CONFIGURATION")
    mirrors = {}
    for row in rows:
        _object(row, {"repository", "issuer", "git_dir"})
        repository, issuer, location = (row[name] for name in ("repository", "issuer", "git_dir"))
        if (not _matches(_REPOSITORY, repository) or not _matches(_ISSUER, issuer)
                or issuer not in keys or type(location) is not str or "\x00" in location):
            raise ConfigurationError("INVALID_CONFIGURATION")
        path = Path(location)
        if not path.is_absolute() or not path.is_dir() or (repository, issuer) in mirrors:
            raise ConfigurationError("INVALID_CONFIGURATION")
        mirrors[repository, issuer] = path.resolve(strict=True)
    return mirrors


def _tenant(identity: str, data: dict, directory: Path) -> tuple[list[str], Tenant]:
    _object(data, {"token_sha256", "policy", "issuer_keys", "mirrors", "revoked"})
    tokens, policy_file, keys, revoked = (
        data[name] for name in ("token_sha256", "policy", "issuer_keys", "revoked")
    )
    if (not _matches(_TENANT, identity) or type(tokens) is not list or not tokens
            or any(not _matches(_DIGEST, item) for item in tokens)
            or not _matches(_POLICY_FILE, policy_file) or type(keys) is not dict or not keys
            or any(not _matches(_ISSUER, issuer) or not _matches(_DIGEST, raw)
                   for issuer, raw in keys.items())
            or type(revoked) is not list):
        raise ConfigurationError("INVALID_CONFIGURATION")
    revocations = set()
    for row in revoked:
        if (type(row) is not list or len(row) != 2 or not _matches(_ISSUER, row[0])
                or not _matches(_ISSUER, row[1])):
            raise ConfigurationError("INVALID_CONFIGURATION")
        revocations.add((row[0], row[1]))
    policy = _read(directory / policy_file)
    validate_policy(policy)
    mirrors = _mirrors(data["mirrors"], keys)
    public_keys = {issuer: bytes.fromhex(raw) for issuer, raw in keys.items()}
    return tokens, Tenant(identity, mirrors, policy, public_keys, frozenset(revocations))


def load_configuration(path: Path) -> dict[str, Tenant]:
    directory = _directory(path.parent)
    raw = _read(directory / path.name)
    try:
        data = json.loads(raw.decode("utf-8"), object_pairs_hook=_pairs)
    except (ValueError, RecursionError) as exc:
        raise ConfigurationError("INVALID_CONFIGURATION") from exc
    _object(data, {"schema_version", "tenants"})
    if (type(data["schema_version"]) is not int or data["schema_version"] != 1
            or type(data["tenants"]) is not dict or not data["tenants"]):
        raise ConfigurationError("INVALID_CONFIGURATION")
    tenants = {}
    for identity, entry in data["tenants"].items():
        tokens, tenant = _tenant(identity, entry, directory)
        for token in tokens:
            if token in tenants:
                raise ConfigurationError("DUPLICATE_CREDENTIAL")
            tenants[token] = tenant
    return tenants


def load_collectors(path: Path, tenants: dict) -> dict:
    directory = _directory(path.parent)
    try:
        data = json.loads(_read(directory / path.name).decode("utf-8"), object_pairs_hook=_pairs)
    except (ValueError, RecursionError) as exc:
        raise ConfigurationError("INVALID_COLLECTOR_CONFIGURATION") from exc
    _object(data, {"schema_version","collectors"})
    if type(data["schema_version"]) is not int or data["schema_version"] != 1 or type(data["collectors"]) is not dict or not data["collectors"]:
        raise ConfigurationError("INVALID_COLLECTOR_CONFIGURATION")
    result = {}
    allowed = {t.identity for t in tenants.values()}
    for identity, entry in data["collectors"].items():
        _object(entry, {"token_sha256","issuer_keys","revoked"})
        tokens, keys, revoked = (entry[k] for k in ("token_sha256","issuer_keys","revoked"))
        if (identity not in allowed or type(tokens) is not list or not tokens
                or any(not _matches(_DIGEST,t) for t in tokens)
                or type(keys) is not dict or not keys
                or any(not _matches(_ISSUER,k) or not _matches(_DIGEST,v) for k,v in keys.items())
                or type(revoked) is not list):
            raise ConfigurationError("INVALID_COLLECTOR_CONFIGURATION")
        if any(type(row) is not list or len(row)!=2 or not _matches(_ISSUER,row[0])
               or not isinstance(row[1],str) or not re.fullmatch(r"[A-Za-z0-9_.:-]{1,128}",row[1])
               for row in revoked):
            raise ConfigurationError("INVALID_COLLECTOR_CONFIGURATION")
        collector=Collector(identity,{k:bytes.fromhex(v) for k,v in keys.items()},frozenset(tuple(row) for row in revoked))
        for token in tokens:
            if token in tenants or token in result:
                raise ConfigurationError("DUPLICATE_CREDENTIAL")
            result[token]=collector
    return result


def _database(path: Path) -> Path:
    target = _directory(path.parent) / path.name
    try:
        info = target.lstat()
    except FileNotFoundError:
        return target
    _protected(info, stat.S_ISREG)
    if info.st_mode & 0o077:
        raise ConfigurationError("UNPROTECTED_PATH")
    return target


class _QuietHandler(WSGIRequestHandler):
    def setup(self):
        self.request.settimeout(10)
        super().setup()

    def log_message(self, format, *args):
        pass


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, required=True)
    parser.add_argument("--database", type=Path, required=True)
    parser.add_argument("--evidence-database", type=Path, help="optional operator-owned historical fixture ledger")
    parser.add_argument("--collector-config", type=Path)
    parser.add_argument("--admission-database", type=Path)
    parser.add_argument("--port", type=int, default=3000)
    parser.add_argument("--check", action="store_true", help="validate startup inputs without serving")
    args = parser.parse_args()
    if not 0 <= args.port <= 65535:
        parser.error("port must be from 0 to 65535")
    os.umask(0o077)
    try:
        tenants = load_configuration(args.config)
        database = _database(args.database)
        evidence_database = _database(args.evidence_database) if args.evidence_database else None
        if evidence_database == database:
            raise ConfigurationError("SEPARATE_EVIDENCE_DATABASE_REQUIRED")
        if bool(args.collector_config) != bool(args.admission_database) or (args.collector_config and evidence_database is None):
            raise ConfigurationError("COLLECTOR_REQUIRES_ADMISSION_AND_EVIDENCE")
        collectors=load_collectors(args.collector_config,tenants) if args.collector_config else None
        admission_database=_database(args.admission_database) if args.admission_database else None
        paths=[p for p in (database,evidence_database,admission_database) if p is not None]
        if len(set(paths))!=len(paths):
            raise ConfigurationError("SEPARATE_DATABASES_REQUIRED")
        if args.check:
            print(json.dumps({"status": "CONFIG_VALID"}))
            return 0
        ledger = EvidenceLedger(evidence_database) if evidence_database is not None else None
        plans=PlanStore(database)
        app = research_api(plans, tenants, evidence_ledger=ledger)
        if collectors is not None:
            app=collector_api(app,FixtureAdmissions(admission_database,plans),ledger,collectors,clock=time.time)
        with make_server("127.0.0.1", args.port, app, handler_class=_QuietHandler) as server:
            print(json.dumps({"status": "SERVING", "host": "127.0.0.1", "port": server.server_port}),
                  flush=True)
            server.serve_forever()
    except (ConfigurationError, PlanBlocked, PlanStoreBlocked, EvidenceBlocked, AdmissionBlocked) as exc:
        print(str(exc), file=sys.stderr)
        return 2
    except (OSError, RuntimeError):
        print("SERVICE_INPUT_UNAVAILABLE", file=sys.stderr)
        return 2
    except KeyboardInterrupt:
        return 0
    return 0


if __name__ == "__main__":
    sys.exit(main())
