"""Lab 09: train candidates, lock validation selections, then score held-out data."""
import argparse
import json
import platform
from pathlib import Path
from datetime import datetime, timezone

import duckdb
import joblib
import numpy as np
import pandas as pd
import sklearn
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import HistGradientBoostingRegressor, RandomForestRegressor
from sklearn.linear_model import Ridge
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

from build_features import FEATURES,TARGETS
from build_gold import sha

SEED=42
TASKS=list(FEATURES)
CATEGORICAL={'expenditure':['state','program'],'enrollment':['state'],'discharge_cost':['age_group','type_of_admission']}
BASELINES={'expenditure':['lag1','prior_growth'],'enrollment':['lag1','lag12'],'discharge_cost':['global_median','group_median']}


def metrics(y,p):
    y=np.asarray(y,dtype=float);p=np.asarray(p,dtype=float)
    if len(y)==0 or len(y)!=len(p) or not np.isfinite(y).all() or not np.isfinite(p).all():raise ValueError('Invalid metrics inputs')
    e=p-y;den=np.abs(y).sum()
    return {'n':len(y),'mae':float(np.abs(e).mean()),'rmse':float(np.sqrt(np.mean(e**2))),
            'wape_pct':float(100*np.abs(e).sum()/den) if den>0 else None,'mean_error':float(e.mean())}


def load_split(root,manifest,task,split):
    p=root/f'{task}_{split}.parquet';m=manifest['datasets'][task]
    if sha(p)!=m['outputs'][p.name]:raise ValueError('Feature hash mismatch: '+p.name)
    d=duckdb.read_parquet(str(p)).df()
    if len(d)!=m['split_rows'][split] or not d.split.eq(split).all():raise ValueError('Incorrect split')
    if FEATURES[task]!=m['features'] or TARGETS[task]!=m['target']:raise ValueError('Feature schema mismatch')
    if d[FEATURES[task]+[TARGETS[task]]].isna().any().any():raise ValueError('Missing model inputs')
    return d


def make_pipeline(task,estimator):
    cat=CATEGORICAL[task];num=[x for x in FEATURES[task] if x not in cat]
    pre=ColumnTransformer([('categorical',OneHotEncoder(handle_unknown='ignore',sparse_output=False),cat),('numeric',StandardScaler(),num)])
    return Pipeline([('preprocess',pre),('regressor',estimator)])


def fit_candidates(task,train):
    y=train[TARGETS[task]].astype(float);x=train[FEATURES[task]]
    models={name:{'kind':name,'task':task} for name in BASELINES[task]}
    if task=='discharge_cost':
        median=float(y.median());group=train.assign(_y=y).groupby(CATEGORICAL[task])['_y'].median().to_dict()
        models['global_median']['median']=median;models['group_median'].update({'median':median,'groups':group})
    candidates={'ridge':Ridge(alpha=10.0)} if task!='discharge_cost' else {}
    if task in ('enrollment','discharge_cost'):
        candidates['random_forest']=RandomForestRegressor(n_estimators=40,max_depth=6,min_samples_leaf=10 if task=='enrollment' else 100,random_state=SEED,n_jobs=2)
        candidates['hist_gradient_boosting']=HistGradientBoostingRegressor(max_iter=80,max_leaf_nodes=15,min_samples_leaf=10 if task=='enrollment' else 100,learning_rate=.08,random_state=SEED,early_stopping=False)
    for name,estimator in candidates.items():
        model=make_pipeline(task,estimator);model.fit(x,y);models[name]={'kind':'sklearn','task':task,'model':model,'estimator':name}
    return models


def predict(bundle,d):
    task=bundle['task'];kind=bundle['kind'];x=d[FEATURES[task]]
    if kind=='sklearn':p=bundle['model'].predict(x)
    elif kind=='lag1':p=x['lag1_usd' if task=='expenditure' else 'lag1_enrollment'].to_numpy(float)
    elif kind=='prior_growth':p=x.lag1_usd.to_numpy(float)*(1+x.prior_growth.to_numpy(float))
    elif kind=='lag12':p=x.lag12_enrollment.to_numpy(float)
    elif kind=='global_median':p=np.full(len(x),bundle['median'])
    elif kind=='group_median':p=np.array([bundle['groups'].get(tuple(v),bundle['median']) for v in x[CATEGORICAL[task]].itertuples(index=False,name=None)])
    else:raise ValueError('Unknown model kind')
    return np.maximum(np.asarray(p,float),0)


def subgroup(task,d,p):
    fields={'expenditure':['state','program'],'enrollment':['state'],'discharge_cost':['age_cohort']}[task]
    frame=d.assign(_prediction=p);out=[]
    for k,g in frame.groupby(fields):
        if not isinstance(k,tuple):k=(k,)
        if len(g)<11 and task=='discharge_cost':continue
        out.append({**dict(zip(fields,k)),**metrics(g[TARGETS[task]],g._prediction)})
    return out


def cluster_mae(d,p):
    frame=pd.DataFrame({'facility':d.facility_group,'error':np.abs(d.target_estimated_cost_usd.astype(float)-p)})
    sums=frame.groupby('facility').error.agg(['sum','count']).to_numpy(float)
    rng=np.random.default_rng(SEED);indices=rng.integers(0,len(sums),size=(1000,len(sums)))
    boot=sums[indices].sum(axis=1);lo,hi=np.quantile(boot[:,0]/boot[:,1],[.025,.975])
    return {'method':'facility-cluster bootstrap, 1000 draws','clusters':len(sums),'mae_95pct_interval':[float(lo),float(hi)]}


def select(root,manifest,out):
    out.mkdir(parents=True,exist_ok=True)
    if (out/'selection_lock.json').exists():raise ValueError('Selection already frozen; use a new experiment directory')
    lock={'seed':SEED,'selection_rule':'minimum validation MAE; ties prefer candidate insertion order','feature_manifest_sha256':None,'tasks':{},'versions':{'python':platform.python_version(),'sklearn':sklearn.__version__,'numpy':np.__version__,'pandas':pd.__version__,'duckdb':duckdb.__version__}}
    for task in TASKS:
        train=load_split(root,manifest,task,'train');valid=load_split(root,manifest,task,'validation')
        models=fit_candidates(task,train);scores={n:metrics(valid[TARGETS[task]],predict(m,valid)) for n,m in models.items()}
        winner=min(scores,key=lambda n:scores[n]['mae']);baseline=min(BASELINES[task],key=lambda n:scores[n]['mae'])
        artifacts={}
        for name in [winner,baseline]:
            if name in artifacts:continue
            path=out/f'{task}_{name}.joblib';joblib.dump(models[name],path);artifacts[name]={'file':path.name,'sha256':sha(path)}
        lock['tasks'][task]={'winner':winner,'baseline':baseline,'validation':scores,'artifacts':artifacts,'feature_columns':FEATURES[task],'target':TARGETS[task]}
        print(task,'selected',winner,'baseline',baseline,flush=True)
    return lock


def evaluate(root,manifest,out,lock):
    results={}
    for task in TASKS:
        info=lock['tasks'][task];test=load_split(root,manifest,task,'test');scores={}
        for name,a in info['artifacts'].items():
            p=out/a['file']
            if sha(p)!=a['sha256']:raise ValueError('Model changed after lock')
            # Only load locally produced, hash-verified joblib artifacts.
            bundle=joblib.load(p);pred=predict(bundle,test);score=metrics(test[TARGETS[task]],pred)
            score['subgroups']=subgroup(task,test,pred)
            if task=='discharge_cost':score['uncertainty']=cluster_mae(test,pred)
            scores[name]=score
        results[task]={'selected':info['winner'],'baseline':info['baseline'],'test':scores}
    return results


def run(root,manifest_path,out,report_path):
    manifest=json.loads(manifest_path.read_text());lock=select(root,manifest,out)
    lock['feature_manifest_sha256']=sha(manifest_path);lock['locked_at_utc']=datetime.now(timezone.utc).isoformat()
    lock_path=out/'selection_lock.json';lock_path.write_text(json.dumps(lock,indent=2)+'\n')
    # Re-read the frozen selection before opening any test file.
    locked=json.loads(lock_path.read_text());report={'validation_lock_sha256':sha(lock_path),'selection':locked,'heldout':evaluate(root,manifest,out,locked),'evaluated_at_utc':datetime.now(timezone.utc).isoformat(),'status':'completed','limitations':'Retrospective final-vintage one-step forecasting; small annual sample; NY facility-ID holdout only; no clinical, causal or individual-risk validation.'}
    report_path.write_text(json.dumps(report,indent=2)+'\n');return report


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--features',type=Path,default=Path('data/features'));p.add_argument('--manifest',type=Path,default=Path('reports/feature_build.json'));p.add_argument('--output',type=Path,default=Path('data/models/lab09_v1'));p.add_argument('--report',type=Path,default=Path('reports/model_evaluation_lab09.json'));a=p.parse_args();run(a.features,a.manifest,a.output,a.report)
