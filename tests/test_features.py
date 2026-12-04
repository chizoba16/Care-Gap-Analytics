import unittest
import duckdb
from build_features import expenditure,enrollment,check,FEATURES,TARGETS


class FeatureTests(unittest.TestCase):
    def test_fiscal_lags_do_not_bridge_missing_year(self):
        with duckdb.connect() as c:
            c.execute("CREATE TABLE fact_expenditure AS SELECT * FROM (VALUES ('NY','medical_assistance',2018,100),('NY','medical_assistance',2019,120),('NY','medical_assistance',2021,200),('NY','medical_assistance',2022,210),('NY','medical_assistance',2023,220)) t(state,program,fiscal_year,total_computable_usd)")
            expenditure(c)
            self.assertEqual(c.sql('SELECT target_fiscal_year,lag1_usd,lag2_usd,target_expenditure_usd FROM expenditure').fetchall(),[(2023,210,200,220)])

    def test_month_lag_exact_date_and_state(self):
        with duckdb.connect() as c:
            c.execute("CREATE TABLE fact_enrollment AS SELECT 'NY' state,m::DATE reporting_month,100+month(m) total_medicaid_enrollment FROM generate_series(DATE '2022-01-01',DATE '2023-01-01',INTERVAL '1 month') t(m) WHERE m<>DATE '2022-11-01'")
            enrollment(c);self.assertEqual(c.table('enrollment').count('*').fetchone()[0],0)
            c.execute("INSERT INTO fact_enrollment VALUES ('NY',DATE '2022-11-01',111)")
            c.execute('DROP TABLE enrollment');enrollment(c)
            self.assertEqual(c.sql('SELECT lag1_enrollment,lag2_enrollment,lag12_enrollment,target_enrollment FROM enrollment').fetchall(),[(112,111,101,101)])

    def test_targets_and_group_ids_not_features(self):
        for n,features in FEATURES.items():
            self.assertNotIn(TARGETS[n],features);self.assertNotIn('split',features);self.assertNotIn('facility_group',features)

    def test_timing_guard(self):
        with duckdb.connect() as c:
            c.execute("CREATE TABLE expenditure AS SELECT * FROM (VALUES ('NY','medical_assistance',2022,2022,100,90,0.1,110,'train'),('NY','medical_assistance',2024,2023,100,90,0.1,110,'validation'),('NY','medical_assistance',2025,2024,100,90,0.1,110,'test')) t(state,program,target_fiscal_year,latest_feature_fiscal_year,lag1_usd,lag2_usd,prior_growth,target_expenditure_usd,split)")
            with self.assertRaisesRegex(ValueError,'Future features'):check(c,'expenditure')
