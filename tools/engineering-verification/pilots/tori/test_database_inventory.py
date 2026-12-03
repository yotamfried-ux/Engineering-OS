import unittest
from database_inventory import describe_sql,InventoryBlocked
class DatabaseInventoryTest(unittest.TestCase):
    def test_classify_migration_for_review(self):
        row=describe_sql("supabase/migrations/20260101000000_initial.sql",b"CREATE TABLE bookings(id int);\nALTER TABLE bookings ENABLE ROW LEVEL SECURITY;\nCREATE POLICY tenant ON bookings USING (true);")
        self.assertEqual(row["kind"],"migration")
        self.assertEqual(row["markers"],["policy","row_security"])
        self.assertEqual(row["review_status"],"REVIEW_REQUIRED")
    def test_flag_sensitive_operations_without_approval(self):
        row=describe_sql("supabase/tests/security.sql",b"select plan(2);\nSELECT net.http_post('local');\nCREATE FUNCTION f() RETURNS int SECURITY DEFINER LANGUAGE SQL AS 'SELECT 1';")
        self.assertEqual(row["kind"],"pgtap_candidate")
        self.assertEqual(row["markers"],["external_or_extension","pgtap_plan","security_definer"])
        self.assertEqual(row["execution_authorized"],False)
    def test_reject_wrong_paths_and_binary(self):
        for path,raw in [("supabase/migrations/../x.sql",b"select 1"),("supabase/migrations/arbitrary.sql",b"select 1"),("supabase/tests/x.sql",b"\xff"),("docs/x.sql",b"select 1")]:
            with self.subTest(path=path):
                with self.assertRaises(InventoryBlocked):describe_sql(path,raw)
