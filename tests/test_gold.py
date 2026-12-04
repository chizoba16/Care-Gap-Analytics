import unittest
import duckdb
from build_gold import assert_unique,reconcile


class GoldTests(unittest.TestCase):
    def test_duplicate_grain_fails(self):
        with duckdb.connect() as c:
            c.execute("CREATE TABLE f AS SELECT * FROM (VALUES ('NY',2024),('NY',2024)) t(state,yr)")
            with self.assertRaises(ValueError):assert_unique(c,'f',['state','yr'])

    def test_null_key_fails(self):
        with duckdb.connect() as c:
            c.execute("CREATE TABLE f AS SELECT NULL::VARCHAR AS state,2024 AS yr")
            with self.assertRaises(ValueError):assert_unique(c,'f',['state','yr'])

    def test_reconciliation_detects_multiplication(self):
        with duckdb.connect() as c:
            reconcile(c,'SELECT 100::DECIMAL(18,2)','SELECT 100::DECIMAL(18,2)')
            with self.assertRaises(ValueError):reconcile(c,'SELECT 200','SELECT 100')
