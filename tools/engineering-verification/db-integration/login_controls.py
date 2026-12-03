"""Verify live SCRAM login and row visibility in the disposable DB fixture."""

import json
import os
import secrets
import subprocess
import sys
import time

from lifecycle_controls import require_fixture_container


_DOCKER = ("docker", "--host", "unix:///var/run/docker.sock")
_ROLES = ("fixture_login_a", "fixture_login_b")
_HBA = b"""local all postgres peer
local postgres fixture_login_a,fixture_login_b scram-sha-256
local all all reject
"""
_SUBJECT = """
SELECT json_build_object(
    'session_user', session_user, 'current_user', current_user,
    'visible_rows', ARRAY(SELECT booking_id FROM verification_fixture.session_bookings ORDER BY booking_id)
);
"""
_CATALOG = """
SELECT json_build_object(
  'rules', (
      SELECT json_agg(json_build_array(type, database, user_name, auth_method, error) ORDER BY rule_number)
      FROM pg_catalog.pg_hba_file_rules
  ),
  'roles', (
      SELECT json_agg(json_build_array(rolname, rolcanlogin, rolsuper, rolbypassrls,
                                       rolpassword LIKE 'SCRAM-SHA-256$%') ORDER BY rolname)
      FROM pg_catalog.pg_authid WHERE rolname IN ('fixture_login_a', 'fixture_login_b')
  ),
  'rows', (
      SELECT json_agg(json_build_array(tenant, booking_id) ORDER BY tenant)
      FROM verification_fixture.session_bookings
  ),
  'row_security_forced', (
      SELECT relforcerowsecurity FROM pg_catalog.pg_class
      WHERE oid = 'verification_fixture.session_bookings'::regclass
  )
);
"""


def _require(condition, reason):
    if not condition:
        raise ValueError(reason)


def _client(name, role, statement, password=None, variables=None):
    env = {"PATH": os.environ["PATH"], "LC_ALL": "C"}
    docker_options = []
    if password is not None:
        docker_options.extend(("--env", "PGPASSWORD"))
        env["PGPASSWORD"] = password
    bindings = [argument for key, value in (variables or {}).items()
                for argument in ("-v", f"{key}={value}")]
    return subprocess.run(
        [*_DOCKER, "exec", "-i", *docker_options, name, "psql", "-X", "-A", "-t",
         "-q", "-w", "-v", "ON_ERROR_STOP=1", "-v", "VERBOSITY=verbose",
         *bindings, "-h", "/var/run/postgresql", "-U", role, "-d", "postgres", "-f", "-"],
        input=statement, text=True, capture_output=True, timeout=5, env=env,
    )


def _query(name, role, statement, password=None, variables=None):
    result = _client(name, role, statement, password, variables)
    _require(result.returncode == 0, "FIXTURE_SQL_FAILED")
    return result.stdout.strip()


def load_fixture_hba(name, policy):
    subprocess.run(
        [*_DOCKER, "exec", "-i", name, "sh", "-ec",
         'umask 077; cat > "$PGDATA/pg_hba.fixture"; mv "$PGDATA/pg_hba.fixture" "$PGDATA/pg_hba.conf"'],
        input=policy, capture_output=True, check=True, timeout=5,
    )
    _require(_query(name, "postgres", "SELECT pg_reload_conf();") == "t", "HBA_RELOAD_FAILED")


def _setup(name, passwords):
    # The generated credential values contain only lowercase hexadecimal characters.
    scripts = ["SET password_encryption = 'scram-sha-256';"]
    scripts.extend(f"CREATE ROLE {role} LOGIN NOSUPERUSER NOBYPASSRLS PASSWORD '{passwords[role]}';"
                   for role in _ROLES)
    scripts.append("""
    CREATE TABLE verification_fixture.session_bookings (
        tenant name NOT NULL, booking_id integer PRIMARY KEY
    );
    INSERT INTO verification_fixture.session_bookings VALUES ('fixture_login_a', 1), ('fixture_login_b', 2);
    ALTER TABLE verification_fixture.session_bookings ENABLE ROW LEVEL SECURITY;
    ALTER TABLE verification_fixture.session_bookings FORCE ROW LEVEL SECURITY;
    CREATE POLICY per_login ON verification_fixture.session_bookings
        USING (tenant = current_user) WITH CHECK (tenant = current_user);
    GRANT USAGE ON SCHEMA verification_fixture TO fixture_login_a, fixture_login_b;
    GRANT SELECT ON verification_fixture.session_bookings TO fixture_login_a, fixture_login_b;
    """)
    _query(name, "postgres", "\n".join(scripts))
    load_fixture_hba(name, _HBA)


def fixture_passwords():
    return {role: secrets.token_hex(24) for role in _ROLES}


def observe(name, *, passwords=None):
    require_fixture_container(name)
    if passwords is None:
        passwords = fixture_passwords()
    _setup(name, passwords)
    first, second = _ROLES
    until = time.monotonic() + 4
    while True:
        missing = _client(name, first, _SUBJECT)
        if missing.returncode == 2 and "no password supplied" in missing.stderr:
            break
        _require(time.monotonic() < until, "PASSWORD_REQUIREMENT_UNOBSERVED")
        time.sleep(0.05)
    _require(not missing.stdout, "UNAUTHENTICATED_OUTPUT")

    subjects = {}
    for role, booking in zip(_ROLES, (1, 2)):
        subject = json.loads(_query(name, role, _SUBJECT, passwords[role]))
        _require(subject == {"session_user": role, "current_user": role, "visible_rows": [booking]},
                 "AUTHENTICATED_SCOPE_MISMATCH")
        subjects[role] = subject

    wrong = _client(name, first, _SUBJECT, secrets.token_hex(24))
    crossed = _client(name, second, _SUBJECT, passwords[first])
    for result in (wrong, crossed):
        _require(result.returncode == 2 and not result.stdout and "password authentication failed" in result.stderr,
                 "INCORRECT_CREDENTIAL_NOT_DENIED")
    switch = _client(name, first, f"SET ROLE {second};", passwords[first])
    _require(switch.returncode == 3 and not switch.stdout and "42501" in switch.stderr,
             "ROLE_BOUNDARY_UNVERIFIED")

    catalog = json.loads(_query(name, "postgres", _CATALOG))
    expected_catalog = {
        "rules": [["local", ["all"], ["postgres"], "peer", None],
                  ["local", ["postgres"], list(_ROLES), "scram-sha-256", None],
                  ["local", ["all"], ["all"], "reject", None]],
        "roles": [[role, True, False, False, True] for role in _ROLES],
        "rows": [[first, 1], [second, 2]],
        "row_security_forced": True,
    }
    _require(catalog == expected_catalog, "AUTH_CATALOG_MISMATCH")
    return {"status": "FIXTURE_SCRAM_SCOPE_OBSERVED", "subjects": subjects,
            "wrong_password_denied": True, "missing_password_denied": True,
            "crossed_password_denied": True, "cross_role_switch_denied": True,
            "catalog": catalog, "release_authorized": False}


if __name__ == "__main__":
    print(json.dumps(observe(sys.argv[1]), sort_keys=True))
