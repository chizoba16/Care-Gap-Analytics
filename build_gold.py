"""Build reproducible, grain-aware CGA Gold DuckDB databases from verified Silver inputs."""
import argparse
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from tempfile import TemporaryDirectory

import duckdb

STATES={'MD':'Maryland','NJ':'New Jersey','NY':'New York','PA':'Pennsylvania','VA':'Virginia'}
INPUTS={
    'enrollment':'cms_enrollment_clean.csv','quality':'cms_core_sets_clean.csv',
    'cms64_detail':'cms64_detail_clean.parquet','cms64_totals':'cms64_reported_totals_clean.parquet',
    'hcpcs':'hhs_hcpcs_provider_state_code_month.parquet','ndc':'hhs_ndc_provider_state_code_month.parquet',
    'hcpcs_audit':'hhs_hcpcs_monthly_audit.parquet','ndc_audit':'hhs_ndc_monthly_audit.parquet',
    'provider':'hhs_provider_enrollment_clean.parquet','sparcs':'sparcs_ny_2024_medicaid_clean.parquet',
    'acs':'acs_county_clean.parquet','private_county':'county_context_joined_private.parquet'}
REPORTS=['enrollment','core_sets','cms64','hhs_provider','sparcs','county_context']


def sha(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()


def literal(v):return "'"+str(v).replace("'","''")+"'"


def verify_inputs(silver,reports,private):
    expected={}; metadata={}
    for name in REPORTS:
        r=json.loads((reports/f'{name}_cleaning.json').read_text()); metadata[name]=r
        if r['validation']!='passed':raise ValueError(f'Unvalidated Silver: {name}')
        expected.update({Path(k).name:v for k,v in r['outputs'].items()})
    selected={k:silver/v for k,v in INPUTS.items() if k!='private_county' or private}
    for k,p in selected.items():
        if not p.is_file() or sha(p)!=expected.get(p.name):raise ValueError(f'Missing or altered Silver input: {p}')
    return selected,metadata


def assert_unique(c,table,key):
    fields=', '.join(key); null=' OR '.join(k+' IS NULL' for k in key)
    if c.sql(f'SELECT count(*) FROM {table} WHERE {null}').fetchone()[0] or c.sql(f'SELECT count(*) FROM (SELECT {fields} FROM {table} GROUP BY {fields} HAVING count(*)>1)').fetchone()[0]:
        raise ValueError(f'Null or repeated grain: {table}')


def scalar(c,q):return c.sql(q).fetchone()[0]


def reconcile(c,left,right):
    if c.sql(left).fetchall()!=c.sql(right).fetchall():raise ValueError('Gold reconciliation mismatch')


def load(c,paths,metadata):
    for key,p in paths.items():
        if key=='private_county':continue
        if p.suffix=='.csv':
            schema=metadata['enrollment' if key=='enrollment' else 'core_sets']['parquet_schema']
            types='{'+','.join(literal(k)+':'+literal(v) for k,v in schema.items())+'}'
            source=f'read_csv({literal(p)},header=true,columns={types})'
        else:source=f'read_parquet({literal(p)})'
        c.execute(f'CREATE TEMP VIEW src_{key} AS SELECT * FROM {source}')


def build_public(c,paths,metadata):
    load(c,paths,metadata)
    c.execute('CREATE TABLE dim_state(state VARCHAR PRIMARY KEY,state_name VARCHAR NOT NULL)')
    c.executemany('INSERT INTO dim_state VALUES (?,?)',list(STATES.items()))
    c.execute("CREATE TABLE dim_county AS SELECT county_fips,state FROM src_acs")
    c.execute("CREATE TABLE dim_month AS SELECT month::DATE AS month,year(month)::INTEGER AS calendar_year,month(month)::INTEGER AS calendar_month FROM generate_series(DATE '2013-01-01',DATE '2026-12-01',INTERVAL '1 month') t(month)")
    c.execute('CREATE TABLE dim_age_cohort AS SELECT * FROM (VALUES (\'adult\',\'18+\'),(\'pediatric\',\'0-17\')) t(age_cohort,age_definition)')
    c.execute('CREATE TABLE fact_enrollment AS SELECT * EXCLUDE (cga_state,state_name),cga_state AS state FROM src_enrollment')
    c.execute('CREATE TABLE fact_quality AS SELECT * EXCLUDE (cga_state,state),cga_state AS state FROM src_quality')
    c.execute('CREATE TABLE fact_expenditure AS SELECT * FROM src_cms64_totals')
    c.execute('CREATE TABLE fact_expenditure_lines AS SELECT * FROM src_cms64_detail WHERE include_in_main_net_sum')
    for name in ['hcpcs','ndc','hcpcs_audit','ndc_audit']:
        c.execute(f'CREATE TABLE fact_{name} AS SELECT * FROM src_{name}')
    c.execute('''CREATE TABLE fact_provider_enrollment_state AS SELECT STATE_CD AS state,count(*) AS enrollment_segments,
        count(*) FILTER(WHERE NOT npi_valid) AS invalid_npi_segments,count(*) FILTER(WHERE open_end_assumed) AS open_end_segments,
        count(*) FILTER(WHERE active_medicaid_evidence) AS active_medicaid_evidence_segments FROM src_provider GROUP BY 1''')
    c.execute('''CREATE TABLE fact_ny_discharge_cohort AS SELECT hospital_state AS state,discharge_year,age_cohort,
        count(*) AS discharges,count(*) FILTER(WHERE ed_indicator) AS ed_involved_discharges,
        count(*) FILTER(WHERE stay_right_censored) AS censored_stays,sum(stay_days_lower_bound) AS stay_days_lower_bound_sum,
        sum(total_costs) AS estimated_hospital_cost_usd,sum(total_charges) AS hospital_charges_usd,
        count(*) FILTER(WHERE high_estimated_cost_review) AS high_cost_review_discharges FROM src_sparcs GROUP BY 1,2,3''')
    c.execute('CREATE TABLE fact_county_acs AS SELECT * FROM src_acs')
    c.execute('''CREATE VIEW v_care_quality AS SELECT *, CASE WHEN state_rate_status='reported' AND rate_used_in_calculating_state_mean_and_median='Yes' AND median IS NOT NULL THEN
        CASE WHEN measure_direction='higher_is_better' THEN median-state_rate_numeric WHEN measure_direction='lower_is_better' THEN state_rate_numeric-median END END AS unfavorable_median_difference FROM fact_quality''')
    c.execute('CREATE VIEW v_expenditure_history AS SELECT state,fiscal_year,program,total_computable_usd,federal_share_usd,state_share_usd FROM fact_expenditure')
    c.execute('''CREATE VIEW v_utilization_ny AS SELECT *,100.0*ed_involved_discharges/nullif(discharges,0) AS ed_involved_discharge_pct,
        estimated_hospital_cost_usd/nullif(discharges,0) AS mean_estimated_cost_usd,
        stay_days_lower_bound_sum::DOUBLE/nullif(discharges,0) AS mean_stay_lower_bound_days FROM fact_ny_discharge_cohort''')
    c.execute('CREATE VIEW v_resource_context AS SELECT * FROM fact_county_acs')
    c.execute('CREATE VIEW v_population_enrollment AS SELECT * FROM fact_enrollment')
    c.execute('''CREATE VIEW v_provider_proxy_monthly AS SELECT 'HCPCS' AS code_system,claim_month,provider_state_proxy,sum(published_cells) AS published_cells,sum(claim_lines) AS claim_lines,sum(source_paid_usd) AS source_paid_usd FROM fact_hcpcs GROUP BY ALL
        UNION ALL SELECT 'NDC',claim_month,provider_state_proxy,sum(published_cells),sum(claim_lines),sum(source_paid_usd) FROM fact_ndc GROUP BY ALL''')
    c.execute('CREATE TABLE metric_catalog(view_name VARCHAR PRIMARY KEY,module VARCHAR,grain VARCHAR,measure_definition VARCHAR,limitations VARCHAR)')
    c.executemany('INSERT INTO metric_catalog VALUES (?,?,?,?,?)',[
        ('v_care_quality','care_gap_detection','state/year/program/measure/definition/population/methodology','Reported rate; direction-adjusted difference from published median only for reported rates included in benchmark','Population indicator; preserve unit and measure variant; not individual care gaps'),
        ('v_expenditure_history','predictive_utilization_spending','state/fiscal year/program','Exact reported main net total, federal and state share USD','Nominal fiscal-year dollars; not a forecast, not age-specific, not patient reimbursement'),
        ('v_utilization_ny','utilization_efficiency','NY/2024/age cohort','ED-involved discharge percentage = ED-involved / all discharges; mean estimated cost = total estimated cost / discharges; mean LOS lower bound includes 120+','Expected primary Medicaid payer; NY facilities only; not unique patients, ED visits, avoidable use or actual reimbursement'),
        ('v_resource_context','resource_allocation','county FIPS/2020-2024 ACS period','Poverty % = below poverty / poverty universe; no-vehicle % = households without vehicle / households; retain approximate MOEs','General population, not individual barriers or outreach priorities; HRSA private database not published'),
        ('v_population_enrollment','population_health','state/reporting month','Final reported enrollment counts by published population','Monthly snapshots not unique annual persons; missing counts are null; Medicaid and CHIP populations differ'),
        ('v_provider_proxy_monthly','utilization_efficiency','code system/provider state proxy/month','Sum published cells, claim lines and source paid USD within one code system','Exploratory selected and assumption-sensitive subset; do not combine HCPCS/NDC or infer claim state, age or actual total state spending')])
    keys={'dim_county':['county_fips'],'dim_month':['month'],'dim_age_cohort':['age_cohort'],'fact_enrollment':['state','reporting_month'],
          'fact_quality':['state','core_set_year','reporting_program','measure_abbreviation','rate_definition','population','methodology'],
          'fact_expenditure':['state','fiscal_year','program'],'fact_expenditure_lines':['state','fiscal_year','program','source_row'],
          'fact_hcpcs':['claim_month','provider_state_proxy','code'],'fact_ndc':['claim_month','provider_state_proxy','code'],
          'fact_provider_enrollment_state':['state'],'fact_ny_discharge_cohort':['state','discharge_year','age_cohort'],'fact_county_acs':['county_fips']}
    for table,key in keys.items():assert_unique(c,table,key)
    for table in keys:
        columns=c.table(table).columns; field='state' if 'state' in columns else 'provider_state_proxy' if 'provider_state_proxy' in columns else None
        if field and scalar(c,f'SELECT count(*) FROM {table} t LEFT JOIN dim_state d ON t.{field}=d.state WHERE d.state IS NULL'):raise ValueError('State orphan: '+table)
    for table,key in [('fact_enrollment','reporting_month'),('fact_hcpcs','claim_month'),('fact_ndc','claim_month')]:
        if scalar(c,f'SELECT count(*) FROM {table} t LEFT JOIN dim_month d ON t.{key}=d.month WHERE d.month IS NULL'):raise ValueError('Month orphan')
    reconcile(c,'SELECT count(*) FROM fact_enrollment','SELECT count(*) FROM src_enrollment')
    reconcile(c,'SELECT count(*) FROM fact_quality','SELECT count(*) FROM src_quality')
    reconcile(c,'SELECT count(*) FROM fact_county_acs','SELECT count(*) FROM src_acs')
    reconcile(c,'SELECT state,fiscal_year,program,sum(total_computable_usd),sum(federal_share_usd),sum(state_share_usd) FROM fact_expenditure_lines GROUP BY 1,2,3 ORDER BY 1,2,3','SELECT state,fiscal_year,program,total_computable_usd,federal_share_usd,state_share_usd FROM fact_expenditure ORDER BY 1,2,3')
    reconcile(c,'SELECT sum(discharges),sum(estimated_hospital_cost_usd),sum(hospital_charges_usd) FROM fact_ny_discharge_cohort','SELECT count(*),sum(total_costs),sum(total_charges) FROM src_sparcs')
    reconcile(c,'SELECT sum(enrollment_segments) FROM fact_provider_enrollment_state','SELECT count(*) FROM src_provider')
    for name in ['hcpcs','ndc']:
        q='sum(published_cells),sum(claim_lines),sum(source_paid_usd)'
        reconcile(c,f'SELECT {q} FROM fact_{name}',f'SELECT {q} FROM src_{name}')
        reconcile(c,f'SELECT {q} FROM fact_{name}',f"SELECT {q} FROM fact_{name}_audit WHERE link_status='unique_in_scope_provider_proxy' AND code_format_ok AND counts_ok AND paid_ok AND NOT extreme_paid")
        reconcile(c,f'SELECT sum(published_cells) FROM fact_{name}_audit',f'SELECT sum(published_cells) FROM src_{name}_audit')
    if scalar(c,'SELECT count(*) FROM fact_county_acs a LEFT JOIN dim_county d USING(county_fips,state) WHERE d.county_fips IS NULL'):raise ValueError('County orphan')
    if scalar(c,'SELECT count(*) FROM fact_ny_discharge_cohort f LEFT JOIN dim_age_cohort d USING(age_cohort) WHERE d.age_cohort IS NULL'):raise ValueError('Age cohort orphan')
    if scalar(c,"SELECT count(*) FROM fact_ny_discharge_cohort WHERE discharges<11 OR state<>'NY'"):raise ValueError('SPARCS disclosure/geography')
    c.execute('CREATE TABLE source_manifest(source_id VARCHAR,filename VARCHAR,sha256 VARCHAR,source_rows BIGINT)')
    c.executemany('INSERT INTO source_manifest VALUES (?,?,?,?)',[(k,p.name,sha(p),scalar(c,f'SELECT count(*) FROM src_{k}')) for k,p in paths.items() if k!='private_county'])
    tables={t:scalar(c,f'SELECT count(*) FROM {t}') for t, in c.sql("SELECT table_name FROM information_schema.tables WHERE table_schema='main' AND table_type='BASE TABLE' ORDER BY 1").fetchall() if not t.startswith('src_')}
    return tables


def run(silver,reports,output,private=False):
    paths,metadata=verify_inputs(silver,reports,private);output.mkdir(parents=True,exist_ok=True)
    with TemporaryDirectory(dir=output) as temp:
        db=Path(temp)/'cga_gold.duckdb'
        with duckdb.connect(str(db)) as c: tables=build_public(c,paths,metadata)
        with duckdb.connect(str(db),read_only=True) as c:
            for t,n in tables.items():
                if scalar(c,f'SELECT count(*) FROM {t}')!=n:raise ValueError('Persistence mismatch')
            for v in ['v_care_quality','v_expenditure_history','v_utilization_ny','v_resource_context','v_population_enrollment','v_provider_proxy_monthly']:scalar(c,f'SELECT count(*) FROM {v}')
        public=output/db.name;db.replace(public)
        if private:
            db_private=Path(temp)/'cga_county_private.duckdb'
            with duckdb.connect(str(db_private)) as c:
                c.execute(f'CREATE TABLE county_context_private AS SELECT * FROM read_parquet({literal(paths["private_county"])})');assert_unique(c,'county_context_private',['county_fips'])
                if scalar(c,'SELECT count(*) FROM county_context_private')!=307:raise ValueError('Private county coverage')
            db_private.replace(output/db_private.name)
    report={'built_at_utc':datetime.now(timezone.utc).isoformat(),'validation':'passed','tables':tables,'source_hashes':{k:sha(p) for k,p in paths.items() if k!='private_county'},'public_db_sha256':sha(public),'private_context_built':private,'checks':['input checksums','key uniqueness and dimension joins','financial and source reconciliation','NY cohort disclosure threshold','database reopen and views']}
    (reports/'gold_build.json').write_text(json.dumps(report,indent=2)+'\n');return report


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--silver',type=Path,default=Path('data/silver'));p.add_argument('--reports',type=Path,default=Path('reports'));p.add_argument('--output',type=Path,default=Path('data/gold'));p.add_argument('--private-context',action='store_true');a=p.parse_args();print(json.dumps(run(a.silver,a.reports,a.output,a.private_context),indent=2))
