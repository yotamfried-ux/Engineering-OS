from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import sqlite3
import tempfile
import unittest
from unittest.mock import patch

from feedback_contract.ledger import FeedbackLedger, LedgerBlocked
from feedback_contract.test_observation import example


class LedgerTest(unittest.TestCase):
    def setUp(self):
        state=tempfile.TemporaryDirectory()
        self.addCleanup(state.cleanup)
        self.path=Path(state.name)/"feedback.sqlite"
        self.ledger=FeedbackLedger(self.path)

    def test_append_only_idempotence_and_reopen(self):
        p=example()
        first,added=self.ledger.append("research",p)
        self.assertTrue(added)
        after=FeedbackLedger(self.path)
        self.assertEqual(after.append("research",p),(first,False))
        self.assertEqual(after.get("research",first["event_id"]),first)
        self.assertEqual(first["label"],"PENDING_REVIEW")
        self.assertFalse(first["release_authorized"])

    def test_tenant_scope_and_invalid_identity(self):
        p=example()
        a,_=self.ledger.append("research",p)
        self.assertIsNone(self.ledger.get("other",a["event_id"]))
        self.assertEqual(self.ledger.group("other",a["fingerprint"]),[])
        with self.assertRaisesRegex(LedgerBlocked,"INVALID_FEEDBACK_TENANT"):
            self.ledger.append("other",p)
        with self.assertRaisesRegex(LedgerBlocked,"INVALID_FEEDBACK_QUERY"):
            self.ledger.group("research",a["fingerprint"],limit=True)

    def test_append_only_journal_rows_reject_changes(self):
        self.ledger.append("research",example())
        with sqlite3.connect(self.path) as conn:
            for statement in ("UPDATE feedback_observations SET tenant='other'",
                              "DELETE FROM feedback_observations",
                              "INSERT OR REPLACE INTO feedback_observations SELECT * FROM feedback_observations"):
                with self.assertRaisesRegex(sqlite3.IntegrityError,"APPEND_ONLY"):
                    conn.execute(statement)

    def test_corruption_is_detected_on_read_and_append(self):
        p=example()
        a,_=self.ledger.append("research",p)
        with sqlite3.connect(self.path) as conn:
            conn.execute("DROP TRIGGER feedback_observations_no_update")
            conn.execute("UPDATE feedback_observations SET payload=?", (b"{}",))
        with self.assertRaisesRegex(LedgerBlocked,"STORED_FEEDBACK_INVALID"):
            self.ledger.get("research",a["event_id"])
        with self.assertRaisesRegex(LedgerBlocked,"STORED_FEEDBACK_INVALID"):
            self.ledger.append("research",p)

    def test_repeated_runs_distinct_and_bounded_group_pagination(self):
        group=None
        all_ids=[]
        for n in range(5):
            a,added=self.ledger.append("research",{**example(),"run_id":"run-"+str(n)})
            self.assertTrue(added)
            group=a["fingerprint"]
            all_ids.append(a["event_id"])
        a=self.ledger.group("research",group,limit=2)
        b=self.ledger.group("research",group,limit=3,after_event_id=a[-1]["event_id"])
        self.assertEqual([row["event_id"] for row in a+b],sorted(all_ids))

    def test_capacity_keeps_existing_idempotence(self):
        with patch("feedback_contract.ledger._MAX_TENANT",1),patch("feedback_contract.ledger._MAX_TOTAL",2):
            p=example()
            self.assertTrue(self.ledger.append("research",p)[1])
            with self.assertRaisesRegex(LedgerBlocked,"FEEDBACK_TENANT_CAPACITY"):
                self.ledger.append("research",{**p,"run_id":"another-run"})
            self.assertTrue(self.ledger.append("other",{**p,"tenant":"other"})[1])
            with self.assertRaisesRegex(LedgerBlocked,"FEEDBACK_STORE_CAPACITY"):
                self.ledger.append("third",{**p,"tenant":"third"})
            self.assertFalse(self.ledger.append("research",p)[1])

    def test_insertion_failure_does_not_reserve_identity(self):
        with sqlite3.connect(self.path) as conn:
            conn.execute("""CREATE TRIGGER reject_observation BEFORE INSERT ON feedback_observations
                         BEGIN SELECT RAISE(ABORT,'test-only'); END""")
        with self.assertRaisesRegex(LedgerBlocked,"FEEDBACK_STORE_UNAVAILABLE"):
            self.ledger.append("research",example())
        with sqlite3.connect(self.path) as conn:
            self.assertEqual(conn.execute("SELECT COUNT(*) FROM feedback_observations").fetchone()[0],0)
            conn.execute("DROP TRIGGER reject_observation")
        self.assertTrue(self.ledger.append("research",example())[1])

    def test_concurrent_replay_has_one_insert(self):
        with ThreadPoolExecutor(max_workers=5) as pool:
            results=list(pool.map(lambda _:self.ledger.append("research",example()),range(5)))
        self.assertEqual(sum(added for _,added in results),1)
        self.assertTrue(all(row==results[0][0] for row,_ in results))
