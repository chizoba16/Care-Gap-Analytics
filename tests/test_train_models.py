import unittest
import numpy as np
import pandas as pd
from train_models import metrics,predict,fit_candidates,make_pipeline,FEATURES
from sklearn.linear_model import Ridge


class ModelTests(unittest.TestCase):
    def test_metrics_and_zero_denominator(self):
        m=metrics([10,20],[12,16]);self.assertEqual(m['mae'],3);self.assertEqual(m['wape_pct'],20);self.assertEqual(m['mean_error'],-1)
        self.assertIsNone(metrics([0],[1])['wape_pct'])
        with self.assertRaises(ValueError):metrics([1],[np.nan])

    def test_persistence_ignores_target(self):
        d=pd.DataFrame([dict(state='NY',program='medical_assistance',target_fiscal_year=2025,lag1_usd=100,lag2_usd=90,prior_growth=.1,target_expenditure_usd=99999)])
        self.assertEqual(predict({'kind':'lag1','task':'expenditure'},d)[0],100)

    def test_group_median_fallback_and_no_facility_feature(self):
        d=pd.DataFrame([dict(age_group='18-29',type_of_admission='Emergency',facility_group='001'),dict(age_group='70 or Older',type_of_admission='Urgent',facility_group='002')])
        b={'kind':'group_median','task':'discharge_cost','median':80,'groups':{('18-29','Emergency'):100}}
        self.assertEqual(predict(b,d).tolist(),[100,80]);self.assertNotIn('facility_group',FEATURES['discharge_cost'])

    def test_encoder_handles_unseen_category(self):
        d=pd.DataFrame([dict(state='NY',program='medical_assistance',target_fiscal_year=2020,lag1_usd=100,lag2_usd=90,prior_growth=.1),dict(state='NY',program='medical_assistance',target_fiscal_year=2021,lag1_usd=110,lag2_usd=100,prior_growth=.1)])
        m=make_pipeline('expenditure',Ridge(alpha=10));m.fit(d,[110,120]);d.loc[0,'state']='PA';self.assertTrue(np.isfinite(m.predict(d)).all())
