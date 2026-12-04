import unittest
from decimal import Decimal
from export_beta import QUERIES,serialize


class BetaExportTests(unittest.TestCase):
    def test_allowlist_excludes_private_and_record_level_sources(self):
        sql=' '.join(QUERIES.values()).lower()
        for forbidden in ('ahrf','facility_group','permanent_facility_id','fact_ny_discharge','src_discharge','npi','patient_id'):
            self.assertNotIn(forbidden,sql)
        self.assertEqual(set(QUERIES),{'states','enrollment','spending','quality','utilization','county','catalog'})

    def test_decimal_serialization(self):
        self.assertEqual(serialize(Decimal('12.34')),12.34)
