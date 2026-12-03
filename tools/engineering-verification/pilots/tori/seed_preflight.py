"""Report seed prerequisites from pinned Tori Git objects without executing SQL."""

import hashlib
import json
import sys
import tomllib
from pathlib import Path

from database_inventory import inventory
from verify_source import git


CONFIG_PATH = "supabase/config.toml"
LOCK_PATH = "package-lock.json"
SOURCE_ANCHORS = {
    "supabase/migrations/20261011000000_foundation.sql": {
        "supabase_roles": "revoke all on schema private from public, anon, authenticated;",
        "postgres_privilege_defaults": "alter default privileges for role postgres",
    },
    "supabase/migrations/20261012000000_tenancy_core.sql": {
        "auth_users_foreign_key": "id uuid primary key references auth.users (id)",
        "auth_uid_function": "and m.user_id = (select auth.uid())",
        "service_role": "grant usage on schema private to service_role;",
    },
    "supabase/migrations/20261013000000_catalog_availability.sql": {
        "btree_gist_in_extensions_schema": "create extension if not exists btree_gist with schema extensions;",
    },
    "supabase/tests/database/000_schema_lint.test.sql": {
        "pgtap_plan": "select plan(14);",
    },
    "supabase/tests/database/030_booking.test.sql": {
        "transactional_fixture_inserts_auth_users": "insert into auth.users (id, aud, role, email,",
        "transaction_rollback": "rollback;",
    },
    "scripts/seed-demo.mjs": {
        "documents_hosted_supabase_endpoint": "https://<ref>.supabase.co",
        "generates_random_password": 'randomBytes(9).toString("base64url")',
    },
    "scripts/strix/seed.mjs": {
        "writes_scanner_credentials": 'writeFileSync("strix-credentials.txt",',
    },
    "scripts/drills/scale-seed.sql": {
        "suppresses_normal_trigger_checks": "set session_replication_role = replica;",
        "documents_800k_appointments": "800k appointments",
    },
}


class SeedPreflightBlocked(ValueError):
    pass


def config_prerequisites(raw):
    try:
        config = tomllib.loads(raw.decode("utf-8"))
    except (UnicodeError, tomllib.TOMLDecodeError) as exc:
        raise SeedPreflightBlocked("INVALID_CONFIG") from exc
    services = ["api", "auth", "local_smtp"]
    try:
        db = config["db"]
        matches = (
            type(db["major_version"]) is int and db["major_version"] == 17
            and db["migrations"] == {"enabled": True, "schema_paths": []}
            and db["migrations"]["enabled"] is True
            and db["seed"] == {"enabled": True, "sql_paths": ["./seed.sql"]}
            and db["seed"]["enabled"] is True
            and all(config[service]["enabled"] is True for service in services)
        )
    except (KeyError, TypeError) as exc:
        raise SeedPreflightBlocked("CONFIG_DRIFT") from exc
    if not matches:
        raise SeedPreflightBlocked("CONFIG_DRIFT")
    return {
        "postgres_major": db["major_version"],
        "configured_services": services,
        "declared_seed": "supabase/seed.sql",
    }


def source_observations(raw, markers):
    observations = {}
    lines = raw.decode("utf-8").splitlines()
    for finding, marker in markers.items():
        line = next((number for number, text in enumerate(lines, 1) if marker in text), None)
        if line is None:
            raise SeedPreflightBlocked("OBSERVATION_DRIFT")
        observations[finding] = line
    return observations


def read_blob(repo, commit, path):
    entry = git(repo, "ls-tree", "-z", commit, "--", path)
    if not entry:
        raise SeedPreflightBlocked("MISSING_SOURCE " + path)
    metadata, observed_path = entry.split(b"\t", 1)
    mode, kind, oid = metadata.decode("ascii").split()
    if mode not in ("100644", "100755") or kind != "blob" or observed_path != path.encode() + b"\0":
        raise SeedPreflightBlocked("UNEXPECTED_SOURCE " + path)
    raw = git(repo, "cat-file", "blob", oid)
    header = f"blob {len(raw)}\0".encode("ascii")
    if hashlib.sha1(header + raw).hexdigest() != oid:
        raise SeedPreflightBlocked("BLOB_DRIFT " + path)
    return raw, {"blob": oid, "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def preflight(repo):
    database = inventory(repo)
    commit = database["target"]["commit"]
    config_raw, config_identity = read_blob(repo, commit, CONFIG_PATH)
    config = config_prerequisites(config_raw)
    if git(repo, "ls-tree", "-z", commit, "--", config["declared_seed"]):
        raise SeedPreflightBlocked("UNEXPECTED_SEED_SOURCE_REVIEW_REQUIRED")

    lock_raw, lock_identity = read_blob(repo, commit, LOCK_PATH)
    cli_version = json.loads(lock_raw)["packages"]["node_modules/supabase"]["version"]
    anchors = {}
    for path, markers in SOURCE_ANCHORS.items():
        raw, identity = read_blob(repo, commit, path)
        anchors[path] = {**identity, "observation_lines": source_observations(raw, markers)}

    entries = json.dumps(database["files"], sort_keys=True, separators=(",", ":")).encode("utf-8")
    return {
        "schema_version": 1,
        "status": "SEED_PREFLIGHT_REVIEW_REQUIRED",
        "decision": "NO_GO",
        "target": database["target"],
        "database_inventory": {
            "counts": database["counts"],
            "file_entries_sha256": hashlib.sha256(entries).hexdigest(),
            "total_bytes": database["total_bytes"],
        },
        "configuration": {**config, **config_identity, "path": CONFIG_PATH},
        "lockfile": {**lock_identity, "path": LOCK_PATH, "declared_cli_version": cli_version},
        "seed_status": "MISSING_CONFIGURED_FILE",
        "source_anchors": anchors,
        "review_required": [
            "ISOLATED_SUPABASE_RUNTIME",
            "MIGRATION_AND_SQL_TEST_SAFETY",
            "DETERMINISTIC_SYNTHETIC_SEED",
            "INDEPENDENT_ADMISSION",
        ],
        "target_status": "NOT_TESTED",
        "target_code_executed": False,
        "target_sql_executed": False,
        "execution_authorized": False,
        "release_authorized": False,
    }


if __name__ == "__main__":
    try:
        print(json.dumps(preflight(Path(sys.argv[1])), indent=2, sort_keys=True))
    except (ValueError, IndexError) as exc:
        raise SystemExit(str(exc)) from None
