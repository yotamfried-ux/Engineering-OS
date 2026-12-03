"""Regression checks for distinctions between syntax, review cues and execution."""

import unittest

from sql_review import SqlReviewBlocked, describe_ast


class SqlStaticReviewTest(unittest.TestCase):
    def test_comments_and_literals_do_not_become_security_statements(self):
        observed = describe_ast(b"-- GRANT SELECT ON bookings TO fixture\nSELECT 'ALTER TABLE bookings DISABLE ROW LEVEL SECURITY';")
        self.assertEqual(observed["statement_types"], {"SelectStmt": 1})
        self.assertEqual(observed["review_statement_ordinals"], {})

    def test_privilege_and_rls_changes_use_exact_statement_ordinals(self):
        observed = describe_ast(b"""
            ALTER TABLE bookings DISABLE ROW LEVEL SECURITY;
            CREATE POLICY limited ON bookings USING (false);
            DROP POLICY limited ON bookings;
            ALTER TABLE bookings FORCE ROW LEVEL SECURITY;
            GRANT SELECT ON bookings TO fixture;
        """)
        self.assertEqual(observed["review_statement_ordinals"],
                         {"rls_disabled": [1], "rls_policy_change": [2, 3],
                          "object_drop_or_truncate": [3], "rls_forced": [4], "privilege_change": [5]})

    def test_routine_and_procedural_bodies_remain_review_required(self):
        observed = describe_ast(b"""
            CREATE FUNCTION sample() RETURNS text LANGUAGE sql SECURITY DEFINER
              AS $$SELECT 'a'$$;
            CREATE FUNCTION sample2() RETURNS text LANGUAGE sql SECURITY INVOKER
              AS $$SELECT 'b'$$;
            DO $$BEGIN NULL; END$$;
        """)
        self.assertEqual(observed["review_statement_ordinals"],
                         {"routine_definition_requires_review": [1, 2], "security_definer": [1],
                          "procedural_block_requires_review": [3]})

    def test_visible_service_calls_extensions_and_pgtap_transaction(self):
        observed = describe_ast(b"""
            BEGIN;
            CREATE EXTENSION IF NOT EXISTS btree_gist;
            SELECT extensions.plan(1), auth.uid();
            SELECT * FROM auth.users;
            SELECT finish();
            ROLLBACK;
        """)
        self.assertEqual(observed["extensions_declared"], ["btree_gist"])
        self.assertEqual(observed["visible_prerequisites"], ["schema_auth"])
        self.assertEqual(observed["pgtap_call_markers"], {"plan": 1, "finish": 1})
        self.assertEqual(observed["transaction_controls"], {"TRANS_STMT_BEGIN": 1, "TRANS_STMT_ROLLBACK": 1})

    def test_copy_file_and_enforcement_change_need_review(self):
        observed = describe_ast(b"COPY example FROM '/tmp/example.csv'; SET row_security = off;")
        self.assertEqual(observed["review_statement_ordinals"],
                         {"copy_external_io": [1], "enforcement_setting_change": [2]})

    def test_invalid_or_empty_grammar_does_not_return_success_or_raw_tokens(self):
        error = describe_ast(b"SELECT (malformed_fixture_token")
        self.assertEqual(error, {"parse_status": "SQL_PARSE_ERROR", "statements": 0})
        self.assertEqual(describe_ast(b"-- comment"), {"parse_status": "SQL_EMPTY_AST", "statements": 0})
        for invalid in (b"", b"SELECT '\0';", b"\xff"):
            with self.subTest(invalid=invalid), self.assertRaises(SqlReviewBlocked):
                describe_ast(invalid)
