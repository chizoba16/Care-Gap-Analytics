import unittest
import pandas as pd
from clean_county_context import ACS, HRSA, clean_acs, clean_hrsa, integrate


def acs():
    return pd.DataFrame([dict(county_fips='36001',state='NY',acs_period='2020-2024',**dict(zip(ACS,['1000','-555555555','900','20','90','10','50000','1000','400','20','40','10'])))])


def hrsa():
    return pd.DataFrame([dict(fips_st_cnty='36001',st_name_abbrev='NY',cnty_name='Albany',fips_st='36',fips_cnty='001',date_file='2025',**dict(zip(HRSA,['2','0','1','3','2','1','0','1'])))])


class CountyTests(unittest.TestCase):
    def test_controlled_moe_and_denominator(self):
        a=clean_acs(acs());self.assertTrue(pd.isna(a.population_moe.iloc[0]));self.assertEqual(a.population_moe_status.iloc[0],'controlled');self.assertEqual(a.poverty_pct.iloc[0],10);self.assertEqual(a.no_vehicle_pct.iloc[0],10)

    def test_invalid_count_and_duplicate_fips(self):
        a=acs();a.loc[0,'B17001_E002']='1000'
        with self.assertRaises(ValueError):clean_acs(a)
        with self.assertRaises(ValueError):clean_acs(pd.concat([acs(),acs()]))

    def test_hpsa_codes_and_exact_join(self):
        h=clean_hrsa(hrsa());self.assertEqual(h.primary_care_hpsa_2025_status.iloc[0],'part_county');self.assertEqual(h.dental_hpsa_2025_status.iloc[0],'none');self.assertEqual(len(integrate(clean_acs(acs()),h)),1)
        h.loc[0,'county_fips']='36003'
        with self.assertRaises(ValueError):integrate(clean_acs(acs()),h)

    def test_moe_ratio_fallback(self):
        a=acs();a.loc[0,'B17001_M002']='1';a.loc[0,'B17001_M001']='100'
        self.assertGreater(clean_acs(a).poverty_pct_moe.iloc[0],0)
