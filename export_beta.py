"""Export an allowlisted, aggregate-only static research beta snapshot."""
import argparse,json
from decimal import Decimal
from pathlib import Path
import duckdb
from build_gold import sha

QUERIES={
 'states':'SELECT * FROM dim_state ORDER BY state',
 'enrollment':'SELECT state,reporting_month,total_medicaid_enrollment,total_chip_enrollment,total_medicaid_and_chip_enrollment,total_adult_medicaid_enrollment,medicaid_and_chip_child_enrollment FROM v_population_enrollment ORDER BY state,reporting_month',
 'spending':'SELECT * FROM v_expenditure_history ORDER BY state,fiscal_year,program',
 'quality':'SELECT state,core_set_year,reporting_program,measure_name,measure_abbreviation,rate_definition,population,methodology,state_rate_status,state_rate_numeric,median,measure_direction,rate_unit,unfavorable_median_difference FROM v_care_quality ORDER BY state,reporting_program,measure_name,rate_definition,population,methodology',
 'utilization':'SELECT state,discharge_year,age_cohort,discharges,ed_involved_discharges,ed_involved_discharge_pct,mean_estimated_cost_usd,mean_stay_lower_bound_days,censored_stays FROM v_utilization_ny ORDER BY age_cohort',
 'county':'SELECT county_fips,state,acs_period,population_estimate,poverty_pct,poverty_pct_moe,no_vehicle_pct,no_vehicle_pct_moe,median_household_income_2024_usd,median_household_income_moe FROM v_resource_context ORDER BY state,county_fips',
 'catalog':'SELECT * FROM metric_catalog ORDER BY view_name',
}


def serialize(x):
    if isinstance(x,Decimal):return float(x)
    return str(x)


def run(db,reports,out):
    gold=json.loads((reports/'gold_build.json').read_text());evaluation=json.loads((reports/'model_evaluation_lab09.json').read_text())
    if sha(db)!=gold['public_db_sha256'] or evaluation['status']!='completed':raise ValueError('Unverified input')
    data={'version':'L10-v1','gold_sha256':sha(db),'evaluation_sha256':sha(reports/'model_evaluation_lab09.json')}
    with duckdb.connect(str(db),read_only=True) as c:
        for k,q in QUERIES.items():
            result=c.execute(q);cols=[x[0] for x in result.description];data[k]=[dict(zip(cols,r)) for r in result.fetchall()]
    data['evaluation']={k:{'selected':v['selected'],'metrics':{m:n for m,n in v['test'][v['selected']].items() if m!='subgroups'}} for k,v in evaluation['heldout'].items()}
    if len(data['states'])!=5 or len(data['county'])!=307 or len(data['enrollment'])!=550 or len(data['quality'])!=1142 or len(data['spending'])!=80 or len(data['utilization'])!=2:raise ValueError('Unexpected snapshot coverage')
    out.parent.mkdir(parents=True,exist_ok=True);out.write_text(json.dumps(data,default=serialize,allow_nan=False,separators=(',',':'))+'\n');return {k:len(v) for k,v in data.items() if isinstance(v,list)}


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--db',type=Path,default=Path('data/gold/cga_gold.duckdb'));p.add_argument('--reports',type=Path,default=Path('reports'));p.add_argument('--output',type=Path,required=True);a=p.parse_args();print(run(a.db,a.reports,a.output))
