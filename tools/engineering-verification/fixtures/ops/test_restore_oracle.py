"""Verify the behavior of a restore evidence oracle, not a database product.

All databases contain generated rows and live in a single temporary directory.
SQLite's native backup API exercises the snapshot boundary. It is not PITR.
"""
import hashlib
import sqlite3
import tempfile
import unittest
from pathlib import Path


class OracleBlocked(ValueError):
    pass


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def independent_restore_check(restored, expected_sha):
    if not restored.is_file() or sha(restored) != expected_sha:
        raise OracleBlocked("RESTORE_BYTES_UNVERIFIED")
    with sqlite3.connect(restored.as_uri() + "?mode=ro", uri=True) as observer:
        integrity = observer.execute("PRAGMA integrity_check").fetchone()
        rows = observer.execute(
            "SELECT tenant, marker FROM markers ORDER BY tenant, marker"
        ).fetchall()
    if integrity != ("ok",) or rows != [
        ("demo-a", "before-checkpoint"), ("demo-b", "other-tenant-marker")
    ]:
        raise OracleBlocked("SNAPSHOT_ORACLE_MISMATCH")
    return {"scope": "SYNTHETIC_SQLITE_SNAPSHOT_ORACLE_ONLY",
            "target_status": "NOT_TESTED", "release_authorized": False,
            "pitr_verified": False, "rows_observed": len(rows)}


class SnapshotTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.source = self.root / "source.sqlite"
        self.backup = self.root / "backup.sqlite"
        self.restored = self.root / "restored.sqlite"
        with sqlite3.connect(self.source) as source:
            source.execute("CREATE TABLE markers(tenant TEXT, marker TEXT, PRIMARY KEY(tenant, marker))")
            source.executemany("INSERT INTO markers VALUES (?,?)",
                               [("demo-a", "before-checkpoint"), ("demo-b", "other-tenant-marker")])
            source.commit()
            with sqlite3.connect(self.backup) as backup:
                source.backup(backup)
            source.execute("INSERT INTO markers VALUES (?,?)", ("demo-a", "after-checkpoint"))
            source.commit()
            self.assertEqual(source.execute("SELECT count(*) FROM markers").fetchone(), (3,))
        self.expected_sha = sha(self.backup)
        with sqlite3.connect(self.backup.as_uri() + "?mode=ro", uri=True) as backup:
            with sqlite3.connect(self.restored) as restored:
                backup.backup(restored)

    def test_observer_reads_only_verified_state(self):
        self.assertEqual(independent_restore_check(self.restored, self.expected_sha),
                         {"scope": "SYNTHETIC_SQLITE_SNAPSHOT_ORACLE_ONLY",
                          "target_status": "NOT_TESTED", "release_authorized": False,
                          "pitr_verified": False, "rows_observed": 2})

    def test_live_bytes_are_not_a_valid_restore(self):
        with self.assertRaisesRegex(OracleBlocked, "RESTORE_BYTES_UNVERIFIED"):
            independent_restore_check(self.source, self.expected_sha)

    def test_wrong_tenant_fails_semantic_oracle_even_with_fresh_hash(self):
        with sqlite3.connect(self.restored) as conn:
            conn.execute("UPDATE markers SET tenant='demo-c' WHERE tenant='demo-b'")
        with self.assertRaisesRegex(OracleBlocked, "SNAPSHOT_ORACLE_MISMATCH"):
            independent_restore_check(self.restored, sha(self.restored))

    def test_late_marker_fails_semantic_oracle_even_with_fresh_hash(self):
        with self.assertRaisesRegex(OracleBlocked, "SNAPSHOT_ORACLE_MISMATCH"):
            independent_restore_check(self.source, sha(self.source))

    def test_missing_restore_fails(self):
        with self.assertRaisesRegex(OracleBlocked, "RESTORE_BYTES_UNVERIFIED"):
            independent_restore_check(self.root / "missing.sqlite", self.expected_sha)


if __name__ == "__main__":
    unittest.main(verbosity=2)
