"""Check the native fixture's recorded tests and separate durable DB snapshot."""

import json
from pathlib import Path
import sys


CHECKS = [
    "tenant_a_visibility", "tenant_b_visibility", "cross_tenant_update", "cross_tenant_delete",
    "own_insert", "own_update", "cross_tenant_insert", "tenant_transfer", "unique_key",
    "positive_seats", "transaction_write_observed", "rollback_completed",
]
EXPECTED = {
    "server_version_num": 170012,
    "listen_addresses": "",
    "row_security_enabled": True,
    "row_security_forced": True,
    "fixture_roles": [["fixture_tenant_a", False, False, False],
                      ["fixture_tenant_b", False, False, False]],
    "rows": [["fixture_tenant_a", 101, 2], ["fixture_tenant_a", 102, 4],
             ["fixture_tenant_b", 201, 3]],
}


def verify(controls, snapshot):
    if json.dumps(controls, sort_keys=True) != json.dumps({"checks": CHECKS}, sort_keys=True):
        raise ValueError("FIXTURE_CHECKS_UNVERIFIED")
    if json.dumps(snapshot, sort_keys=True) != json.dumps(EXPECTED, sort_keys=True):
        raise ValueError("BACKEND_STATE_MISMATCH")
    return {"status": "FIXTURE_DB_OBSERVED", "fixture_checks": len(CHECKS),
            "durable_rows": len(EXPECTED["rows"]), "release_authorized": False}


def main():
    directory = Path(sys.argv[1])
    result = verify(*(json.loads((directory / filename).read_bytes()) for filename in
                      ("controls.json", "backend-snapshot.json")))
    print(json.dumps(result, sort_keys=True))


if __name__ == "__main__":
    main()
