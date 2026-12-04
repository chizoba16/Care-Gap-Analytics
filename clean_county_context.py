"""Validate five-state ACS and selected government-source AHRF county context."""
import argparse
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd

STATES = {'24':'MD','34':'NJ','36':'NY','42':'PA','51':'VA'}
EXPECTED = {'MD':24,'NJ':21,'NY':62,'PA':67,'VA':133}
ACS = {'B01003_E001':'population_estimate','B01003_M001':'population_moe',
       'B17001_E001':'poverty_universe','B17001_M001':'poverty_universe_moe',
       'B17001_E002':'people_below_poverty','B17001_M002':'people_below_poverty_moe',
       'B19013_E001':'median_household_income_2024_usd','B19013_M001':'median_household_income_moe',
       'B08201_E001':'households','B08201_M001':'households_moe',
       'B08201_E002':'households_no_vehicle','B08201_M002':'households_no_vehicle_moe'}
HRSA = {'hpsa_prim_care_25':'primary_care_hpsa_2025','hpsa_dent_25':'dental_hpsa_2025',
        'hpsa_mentl_hlth_25':'mental_health_hpsa_2025','rural_urban_contnm_23':'rural_urban_continuum_2023',
        'nhsc_sites_24':'nhsc_sites_with_providers_2024','nhsc_prim_care_sites_24':'nhsc_primary_care_sites_2024',
        'nhsc_dent_sites_24':'nhsc_dental_sites_2024','nhsc_mentl_hlth_sites_24':'nhsc_mental_health_sites_2024'}
HPSA = {0:'none',1:'whole_county',2:'part_county'}


def sha(path):
    with path.open('rb') as f: return hashlib.file_digest(f,'sha256').hexdigest()


def keys(df):
    if not df.county_fips.str.fullmatch(r'\d{5}').all() or df.county_fips.duplicated().any():
        raise ValueError('Invalid or duplicate county FIPS')
    if not df.county_fips.str[:2].map(STATES).eq(df.state).all():
        raise ValueError('County/state mismatch')


def count_column(s):
    if not s.str.fullmatch(r'\d+|').all():
        raise ValueError(f'Unexpected numeric token in {s.name}')
    return pd.to_numeric(s.replace('',pd.NA),errors='raise').astype('Int64')


def proportion(a,b,ma,mb):
    if (a>b).fillna(False).any(): raise ValueError('Numerator exceeds denominator')
    p=a/b.mask(b.eq(0))
    rad=ma.astype('Float64')**2-p**2*mb.astype('Float64')**2
    rad=rad.mask(rad.lt(0),ma.astype('Float64')**2+p**2*mb.astype('Float64')**2)
    rad=rad.mask(p.eq(1),ma.astype('Float64')**2)
    return p*100, np.sqrt(rad)/b.mask(b.eq(0))*100


def clean_acs(raw):
    x=raw[['county_fips','state','acs_period',*ACS]].copy(); keys(x)
    if not x.acs_period.eq('2020-2024').all(): raise ValueError('Wrong ACS vintage')
    x['population_moe_status']=x.B01003_M001.map({'-555555555':'controlled','':'missing'}).fillna('reported')
    x['B01003_M001']=x.B01003_M001.replace('-555555555','')
    for c in ACS: x[c]=count_column(x[c])
    x=x.rename(columns=ACS)
    x['poverty_pct'],x['poverty_pct_moe']=proportion(x.people_below_poverty,x.poverty_universe,x.people_below_poverty_moe,x.poverty_universe_moe)
    x['no_vehicle_pct'],x['no_vehicle_pct_moe']=proportion(x.households_no_vehicle,x.households,x.households_no_vehicle_moe,x.households_moe)
    return x


def clean_hrsa(raw):
    x=raw[['fips_st_cnty','st_name_abbrev','cnty_name','fips_st','fips_cnty','date_file',*HRSA]].copy()
    x=x.rename(columns={'fips_st_cnty':'county_fips','st_name_abbrev':'state','cnty_name':'county_name'})
    keys(x)
    if not (x.fips_st+x.fips_cnty).eq(x.county_fips).all() or not x.date_file.eq('2025').all():
        raise ValueError('AHRF key or release mismatch')
    x=x.drop(columns=['fips_st','fips_cnty','date_file']).rename(columns=HRSA)
    for c in HRSA.values(): x[c]=count_column(x[c])
    for c in ['primary_care_hpsa_2025','dental_hpsa_2025','mental_health_hpsa_2025']:
        if not x[c].dropna().isin(HPSA).all(): raise ValueError('Unknown HPSA code')
        x[c+'_status']=x[c].map(HPSA).astype('string')
    if not x.rural_urban_continuum_2023.dropna().between(1,9).all(): raise ValueError('Unknown rural-urban code')
    x['ahrf_release']='2024-2025'
    return x


def integrate(acs,hrsa):
    if set(acs.county_fips)!=set(hrsa.county_fips): raise ValueError('Unmatched county keys')
    x=acs.merge(hrsa,on=['county_fips','state'],validate='one_to_one')
    if len(x)!=len(acs) or len(x)!=len(hrsa): raise ValueError('County join lost rows')
    return x.sort_values('county_fips').reset_index(drop=True)


def run(root, report_path):
    inputs=[root/'processed/acs_2020_2024_five_states.csv',root/'processed/ahrf_2024_2025_five_states.csv',root/'raw/hrsa/AHRF_USER_TECH_2024-2025.zip']
    expected=['cbf8852acdf734d4b1287c46dd9e5c49cdfdd2676bd230c69f4102a3344b5ac2','7db5a65f9fbf7d145ffc229276761e1efe8ee2ed3e84cbaa34abbd1cc40eb663','aa03026107b8acf7fd5c5f2d0c96c30b44d254cbb122a31141a3aee2d726f680']
    if [sha(p) for p in inputs]!=expected: raise ValueError('Input checksum mismatch')
    raw_a,raw_h=(pd.read_csv(p,dtype=str,keep_default_na=False) for p in inputs[:2])
    a,h=clean_acs(raw_a),clean_hrsa(raw_h); x=integrate(a,h)
    if x.state.value_counts().to_dict()!=EXPECTED: raise ValueError('County coverage mismatch')
    out=root/'silver';out.mkdir(parents=True,exist_ok=True)
    paths=[]
    with duckdb.connect() as con:
        for name,frame in [('acs_county_clean',a),('ahrf_county_selected_private',h),('county_context_joined_private',x)]:
            csv=out/(name+'.csv');parquet=out/(name+'.parquet')
            frame.to_csv(csv,index=False);con.register('frame',frame)
            con.table('frame').write_parquet(str(parquet),compression='zstd')
            pd.testing.assert_frame_equal(con.table('frame').order('county_fips').df(),con.read_parquet(str(parquet)).order('county_fips').df())
            paths.extend([csv,parquet])
    report={'input_rows':{'acs':len(raw_a),'ahrf':len(raw_h)},'input_columns':{'acs':len(raw_a.columns),'ahrf':len(raw_h.columns)},
            'joined_rows':len(x),'joined_columns':len(x.columns),'state_counts':EXPECTED,'unmatched_keys':0,'duplicate_keys':0,
            'acs_controlled_population_moe':int(a.population_moe_status.eq('controlled').sum()),
            'acs_missing_by_field':{k:int(v) for k,v in a.isna().sum().items()},'ahrf_selected_missing_by_field':{k:int(v) for k,v in h.isna().sum().items()},
            'acs_source_mapping':ACS,'ahrf_selected_mapping':HRSA,'inputs':{str(p):sha(p) for p in inputs},'outputs':{str(p):sha(p) for p in paths},
            'ahrf_redistribution':'private local analysis only; no AHRF-derived data in download or GitHub; AMA/AHA/ADA fields excluded',
            'parquet_roundtrip':'passed','validation':'passed','built_at_utc':datetime.now(timezone.utc).isoformat()}
    report_path.parent.mkdir(parents=True,exist_ok=True);report_path.write_text(json.dumps(report,indent=2)+'\n')
    return report


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--data-dir',type=Path,default=Path('data'));parser.add_argument('--report',type=Path,default=Path('reports/county_context_cleaning.json'))
    args=parser.parse_args();print(json.dumps(run(args.data_dir,args.report),indent=2))
