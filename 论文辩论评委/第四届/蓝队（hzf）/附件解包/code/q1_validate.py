#!/usr/bin/python3
# AI-assisted development: DeepSeek Harness 0.2.1-rc.2; software attribution: DeepSeek Harness.
# Session routes: gpt-6.1-sol / deepseek-flash; date: 2026-10-23.
# Contributions and verification: paper/AI工具使用详情说明.md; no manual-review claim.
"""Independent metric, artifact and Ridge-solver checks for Q1."""
import os
for k in ['OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','VECLIB_MAXIMUM_THREADS']:
    os.environ[k]='1'
from pathlib import Path
import json
import joblib
import numpy as np
import pandas as pd
from sklearn.linear_model import Ridge
from sklearn.model_selection import KFold
from q1_train import pipeline, metrics, SEED
from q1_interface import predict_profiles, proxy_grades

ROOT=Path(__file__).resolve().parents[2]
OUT=ROOT/'赛道A-啤酒/output/q1'
DATA=ROOT/'题目/初赛赛题/赛道A/附件'

def main():
    b=joblib.load(OUT/'model.joblib');x=pd.read_csv(DATA/'1.csv');panel=pd.read_csv(DATA/'4.csv').set_index('beer').loc[x.beer];y=panel[b['targets']].to_numpy()
    result={}
    m=pd.read_csv(OUT/'metrics.csv');folds=pd.read_csv(OUT/'cv_folds.csv')
    assert len(folds)==250 and folds.beer.is_unique
    for name in m.model:
        p=pd.read_csv(OUT/('oof_%s.csv'%name))
        assert p.beer.equals(x.beer) and np.isfinite(p[b['targets']].to_numpy()).all()
        mm=metrics(y,p[b['targets']].to_numpy(),y.std(0))
        rr=m[m.model==name].iloc[0]
        for k,v in mm.items(): assert np.isclose(v,rr[k],atol=1e-12)
    result['oof_metrics_independently_recomputed']=True
    result['all_primary_oof_predictions_finite']=True
    api=predict_profiles(x.head(4));fitted=pd.read_csv(OUT/'predictions_fitted_standardized.csv')
    assert np.allclose(api,fitted[b['targets']].head(4),rtol=1e-12,atol=1e-12)
    assert proxy_grades(api).isin(range(7)).all().all()
    result['api_matches_saved_final_predictions']=True
    try:predict_profiles(x.drop(columns=b['features'][0]))
    except ValueError: result['api_missing_column_rejected']=True
    else:raise AssertionError('missing column not rejected')
    mapping=pd.read_csv(OUT/'target_mapping.csv')
    summary=pd.read_csv(OUT/'summary_standardized_all250.csv').set_index('Beer')
    oof=pd.read_csv(OUT/'predictions_oof_standardized.csv').set_index('beer')
    for _,r in mapping.iterrows():assert np.allclose(summary.loc[oof.index,r.summary_name],oof[r.target])
    assert pd.read_csv(OUT/'summary_standardized_examples12.csv').Beer.tolist()==list(range(1,13))
    assert pd.read_csv(OUT/'summary_raw_0_6_unidentifiable_all250.csv').iloc[:,1:-1].isna().all().all()
    result['summary_all50_column_mapping_correct']=True
    result['summary12_ids_exactly_1_through_12']=True
    result['raw_0_6_unknowns_preserved']=True
    tuning=json.loads((OUT/'tuning.json').read_text());svd=np.empty_like(y)
    for fold,(tr,te) in enumerate(KFold(5,shuffle=True,random_state=SEED).split(x),1):
        alpha=[r['best_params']['reg__regressor__alpha'] for r in tuning if r['fold']==fold and r['model']=='Ridge'][0]
        est=pipeline(Ridge(alpha=alpha,solver='svd')).fit(x[b['features']].iloc[tr],y[tr]);svd[te]=est.predict(x[b['features']].iloc[te])
    saved=pd.read_csv(OUT/'oof_Ridge.csv')[b['targets']].to_numpy()
    result['ridge_svd_vs_default_max_abs_difference']=float(np.max(abs(svd-saved)))
    result['ridge_svd_rmse']=float(np.sqrt(np.mean((svd-y)**2)))
    result['n_chemical_columns']=len(b['features']);result['n_targets']=len(b['targets'])
    (OUT/'validation.json').write_text(json.dumps(result,indent=2))
    print(json.dumps(result,indent=2))

if __name__=='__main__':main()
