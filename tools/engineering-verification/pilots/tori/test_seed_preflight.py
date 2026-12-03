import unittest

from seed_preflight import SeedPreflightBlocked, config_prerequisites, source_observations


CONFIG = b'''[api]
enabled = true
[auth]
enabled = true
[local_smtp]
enabled = true
[db]
major_version = 17
[db.migrations]
enabled = true
schema_paths = []
[db.seed]
enabled = true
sql_paths = ["./seed.sql"]
'''


class SeedPreflightTests(unittest.TestCase):
    def test_pinned_configuration(self):
        self.assertEqual(config_prerequisites(CONFIG), {
            "postgres_major": 17,
            "configured_services": ["api", "auth", "local_smtp"],
            "declared_seed": "supabase/seed.sql",
        })

    def test_config_drift_blocks(self):
        for old, new in (
            (b'major_version = 17', b'major_version = 16'),
            (b'enabled = true\nschema_paths', b'enabled = false\nschema_paths'),
            (b'schema_paths = []', b'schema_paths = ["./schema.sql"]'),
            (b'enabled = true\nsql_paths', b'enabled = false\nsql_paths'),
            (b'./seed.sql', b'../seed.sql'),
            (b'"./seed.sql"', b'"./seed.sql", "./other.sql"'),
            (b'[auth]\nenabled = true', b'[auth]\nenabled = false'),
        ):
            with self.subTest(old=old, new=new):
                with self.assertRaisesRegex(SeedPreflightBlocked, '^CONFIG_DRIFT$'):
                    config_prerequisites(CONFIG.replace(old, new))

    def test_invalid_config_blocks(self):
        for raw in (b'\xff', b'[db', CONFIG + b'enabled = true\n'):
            with self.subTest(raw=raw):
                with self.assertRaisesRegex(SeedPreflightBlocked, '^INVALID_CONFIG$'):
                    config_prerequisites(raw)

    def test_source_observation_binds_lines_and_requires_marker(self):
        markers = {"test_uses_pgtap": "select plan(14);"}
        raw = b'begin;\nselect plan(14);\nrollback;\n'
        self.assertEqual(source_observations(raw, markers), {"test_uses_pgtap": 2})
        with self.assertRaisesRegex(SeedPreflightBlocked, '^OBSERVATION_DRIFT$'):
            source_observations(raw.replace(b'14', b'13'), markers)


if __name__ == '__main__':
    unittest.main()
