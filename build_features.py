"""Build frozen, leakage-aware public-data features for CGA (no training)."""
import argparse
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from tempfile import TemporaryDirectory

import duckdb

from build_gold import assert_unique, literal, sha

FEATURES = {
    'expenditure': ['state','program','target_fiscal_year','lag1_usd','lag2_usd','prior_growth'],
    'enrollment': ['state','target_month_of_year','lag1_enrollment','lag2_enrollment','lag3_enrollment','lag12_enrollment','prior_3month_mean'],
    'discharge_cost': ['age_group','type_of_admission'],
}
TARGETS={'expenditure':'target_expenditure_usd','enrollment':'target_enrollment','discharge_cost':'target_estimated_cost_usd'}


def expenditure(c):
    c.execute('''CREATE TEMP TABLE expenditure AS SELECT t.state,t.program,t.fiscal_year AS target_fiscal_year,
        t.fiscal_year-1 AS latest_feature_fiscal_year,a.total_computable_usd AS lag1_usd,b.total_computable_usd AS lag2_usd,
        (a.total_computable_usd-b.total_computable_usd)::DOUBLE/nullif(b.total_computable_usd,0) AS prior_growth,
        t.total_computable_usd AS target_expenditure_usd,
        CASE WHEN t.fiscal_year<=2022 THEN 'train' WHEN t.fiscal_year<=2024 THEN 'validation' ELSE 'test' END AS split
        FROM fact_expenditure t JOIN fact_expenditure a ON a.state=t.state AND a.program=t.program AND a.fiscal_year=t.fiscal_year-1
        JOIN fact_expenditure b ON b.state=t.state AND b.program=t.program AND b.fiscal_year=t.fiscal_year-2
        WHERE t.total_computable_usd IS NOT NULL AND a.total_computable_usd>0 AND b.total_computable_usd>0''')
    assert_unique(c,'expenditure',['state','program','target_fiscal_year'])


def enrollment(c):
    c.execute('''CREATE TEMP TABLE enrollment AS SELECT t.state,t.reporting_month AS target_month,
        month(t.reporting_month) AS target_month_of_year,a.reporting_month AS latest_feature_month,
        a.total_medicaid_enrollment AS lag1_enrollment,b.total_medicaid_enrollment AS lag2_enrollment,
        d.total_medicaid_enrollment AS lag3_enrollment,y.total_medicaid_enrollment AS lag12_enrollment,
        (a.total_medicaid_enrollment+b.total_medicaid_enrollment+d.total_medicaid_enrollment)/3.0 AS prior_3month_mean,
        t.total_medicaid_enrollment AS target_enrollment,
        CASE WHEN t.reporting_month<DATE '2024-01-01' THEN 'train' WHEN t.reporting_month<DATE '2025-01-01' THEN 'validation' ELSE 'test' END AS split
        FROM fact_enrollment t JOIN fact_enrollment a ON a.state=t.state AND a.reporting_month=t.reporting_month-INTERVAL '1 month'
        JOIN fact_enrollment b ON b.state=t.state AND b.reporting_month=t.reporting_month-INTERVAL '2 months'
        JOIN fact_enrollment d ON d.state=t.state AND d.reporting_month=t.reporting_month-INTERVAL '3 months'
        JOIN fact_enrollment y ON y.state=t.state AND y.reporting_month=t.reporting_month-INTERVAL '12 months'
        WHERE t.total_medicaid_enrollment IS NOT NULL AND a.total_medicaid_enrollment IS NOT NULL AND b.total_medicaid_enrollment IS NOT NULL
        AND d.total_medicaid_enrollment IS NOT NULL AND y.total_medicaid_enrollment IS NOT NULL''')
    assert_unique(c,'enrollment',['state','target_month'])


def discharge_cost(c,path):
    # Facility-level deterministic holdout, because no exact dates or patient IDs are released.
    c.execute(f'''CREATE TEMP VIEW src_discharge AS SELECT * FROM read_parquet({literal(path)})''')
    c.execute('''CREATE TEMP TABLE discharge_cost AS SELECT permanent_facility_id AS facility_group,
        age_group,age_cohort,type_of_admission,total_costs AS target_estimated_cost_usd,
        CASE WHEN substr(sha256('CGA-L08-v1:'||permanent_facility_id),1,2)<'b3' THEN 'train'
             WHEN substr(sha256('CGA-L08-v1:'||permanent_facility_id),1,2)<'d9' THEN 'validation' ELSE 'test' END AS split
        FROM src_discharge WHERE NOT facility_redacted AND permanent_facility_id IS NOT NULL AND total_costs IS NOT NULL AND total_costs>=0''')
    if c.sql('SELECT count(*) FROM (SELECT facility_group FROM discharge_cost GROUP BY 1 HAVING count(DISTINCT split)>1)').fetchone()[0]:
        raise ValueError('Facility overlap across splits')


def check(c,name):
    cols=FEATURES[name]+[TARGETS[name],'split'];null=' OR '.join(x+' IS NULL' for x in cols)
    if c.sql(f'SELECT count(*) FROM {name} WHERE {null}').fetchone()[0]:raise ValueError('Missing model input: '+name)
    counts=dict(c.sql(f'SELECT split,count(*) FROM {name} GROUP BY 1').fetchall())
    if set(counts)!={'train','validation','test'}:raise ValueError('Missing split: '+name)
    if name in ['expenditure','enrollment']:
        timing='target_fiscal_year' if name=='expenditure' else 'target_month'
        bounds=dict((s,(a,b)) for s,a,b in c.sql(f'SELECT split,min({timing}),max({timing}) FROM {name} GROUP BY 1').fetchall())
        if not bounds['train'][1]<bounds['validation'][0] or not bounds['validation'][1]<bounds['test'][0]:raise ValueError('Temporal split overlap')
        timecheck='latest_feature_fiscal_year>=target_fiscal_year' if name=='expenditure' else 'latest_feature_month>=target_month'
        if c.sql(f'SELECT count(*) FROM {name} WHERE {timecheck}').fetchone()[0]:raise ValueError('Future features')
    return counts


def run(gold,sparcs,reports,out):
    gold_hash=json.loads((reports/'gold_build.json').read_text())['public_db_sha256']
    sparcs_hash=json.loads((reports/'sparcs_cleaning.json').read_text())['outputs']['data/silver/sparcs_ny_2024_medicaid_clean.parquet']
    if sha(gold)!=gold_hash or sha(sparcs)!=sparcs_hash:raise ValueError('Input hash mismatch')
    out.mkdir(parents=True,exist_ok=True);result={'sources':{'gold_sha256':gold_hash,'sparcs_sha256':sparcs_hash},'datasets':{},'model_trained':False}
    with TemporaryDirectory(dir=out) as temp,duckdb.connect(str(gold),read_only=True) as c:
        expenditure(c);enrollment(c);discharge_cost(c,sparcs)
        source_counts={'expenditure':c.table('fact_expenditure').count('*').fetchone()[0],'enrollment':c.table('fact_enrollment').count('*').fetchone()[0],'discharge_cost':c.table('src_discharge').count('*').fetchone()[0]}
        for name in FEATURES:
            counts=check(c,name);n=sum(counts.values());files={}
            for split in ['train','validation','test']:
                p=Path(temp)/f'{name}_{split}.parquet'
                c.execute(f'COPY (SELECT * FROM {name} WHERE split={literal(split)}) TO {literal(p)} (FORMAT PARQUET,COMPRESSION ZSTD)')
                # Verify each export's entire row multiset and exact schema against the source selection.
                if c.read_parquet(str(p)).count('*').fetchone()[0]!=counts[split] or c.sql(f'SELECT count(*) FROM (SELECT * FROM {name} WHERE split={literal(split)} EXCEPT ALL SELECT * FROM read_parquet({literal(p)}))').fetchone()[0]:raise ValueError('Export mismatch')
                files[p.name]=sha(p)
            info={'source_rows':source_counts[name],'eligible_rows':n,'excluded_rows':source_counts[name]-n,'split_rows':counts,'features':FEATURES[name],'target':TARGETS[name],'outputs':files}
            if name=='discharge_cost':
                info['facility_groups_by_split']=dict(c.sql('SELECT split,count(DISTINCT facility_group) FROM discharge_cost GROUP BY 1').fetchall())
                info['age_cohorts_by_split']=[{'split':s,'age_cohort':a,'rows':n} for s,a,n in c.sql('SELECT split,age_cohort,count(*) FROM discharge_cost GROUP BY 1,2 ORDER BY 1,2').fetchall()]
            else:
                time='target_fiscal_year' if name=='expenditure' else 'target_month'
                info['target_bounds']={s:[str(a),str(b)] for s,a,b in c.sql(f'SELECT split,min({time}),max({time}) FROM {name} GROUP BY 1').fetchall()}
            result['datasets'][name]=info
        for p in Path(temp).iterdir():p.replace(out/p.name)
    result.update({'built_at_utc':datetime.now(timezone.utc).isoformat(),'validation':'passed','limitations':'Retrospective final-release lags, not vintage/as-of real-time availability; enrollment and spending all ages; NY hospital grouped cross-sectional holdout, not temporal or patient-level.'})
    (reports/'feature_build.json').write_text(json.dumps(result,indent=2)+'\n');return result


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--gold',type=Path,default=Path('data/gold/cga_gold.duckdb'));p.add_argument('--sparcs',type=Path,default=Path('data/silver/sparcs_ny_2024_medicaid_clean.parquet'));p.add_argument('--reports',type=Path,default=Path('reports'));p.add_argument('--output',type=Path,default=Path('data/features'));a=p.parse_args();print(json.dumps(run(a.gold,a.sparcs,a.reports,a.output),indent=2))
