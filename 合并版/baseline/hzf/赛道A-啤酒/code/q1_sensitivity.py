#!/usr/bin/python3
# AI-assisted development: DeepSeek Harness 0.2.1-rc.2; software attribution: DeepSeek Harness.
# Session routes: gpt-6.1-sol / deepseek-flash; date: 2026-10-23.
# Contributions and verification: paper/AI工具使用详情说明.md; no manual-review claim.
"""Supplemental fixed-specification diagnostics; does not overwrite primary nested-CV results."""
import os
for k in ['OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','VECLIB_MAXIMUM_THREADS']:
    os.environ[k]='1'
from pathlib import Path
import json
import joblib
import numpy as np
import pandas as pd
from sklearn.base import clone
from sklearn.model_selection import KFold
from q1_train import metrics, SEED

ROOT=Path(__file__).resolve().parents[2]
OUT=ROOT/'赛道A-啤酒/output/q1'
DATA=ROOT/'题目/初赛赛题/赛道A/附件'

def main():
    b=joblib.load(OUT/'model.joblib');raw=pd.read_csv(DATA/'1.csv');panel=pd.read_csv(DATA/'4.csv').set_index('beer').loc[raw.beer]
    x=raw[b['features']];y=panel[b['targets']].to_numpy();scale=y.std(0)
    folds=list(KFold(5,shuffle=True,random_state=SEED).split(x))
    masked={r:np.empty_like(y) for r in [.05,.10,.20]}
    permuted=np.empty_like(y);yp=y[np.random.RandomState(SEED+2).permutation(len(y))]
    grades_affine=np.empty_like(y,dtype=int)
    # ExtraTrees fixed final specification; repeat downstream after selection, not new nested evidence.
    for fold,(tr,te) in enumerate(folds):
        model=clone(b['model']).fit(x.iloc[tr],y[tr])
        for r in masked:
            xt=x.iloc[te].copy();rng=np.random.RandomState(SEED+1000+fold)
            mask=rng.rand(*xt.shape)<r;xt=xt.mask(mask)
            masked[r][te]=model.predict(xt)
        null=clone(b['model']).fit(x.iloc[tr],yp[tr]);permuted[te]=null.predict(x.iloc[te])
        oof=pd.read_csv(OUT/'predictions_oof_standardized.csv')[b['targets']].to_numpy()[te]
        low=y[tr].min(0);high=y[tr].max(0)
        grades_affine[te]=np.clip(np.floor(6*(oof-low)/(high-low)+.5),0,6).astype(int)
    rows=[]
    for r,pred in masked.items():
        rows.append(dict(scenario='additional_test_only_MCAR_mask_%d_percent'%round(r*100),**metrics(y,pred,scale)))
    rows.append(dict(scenario='permuted_label_rows_final_ExtraTrees_negative_control',**metrics(yp,permuted,scale)))
    pd.DataFrame(rows).to_csv(OUT/'supplemental_sensitivity.csv',index=False)
    ecdf=pd.read_csv(OUT/'predictions_oof_proxy_0_6.csv')[b['targets']].to_numpy()
    agree=[]
    for j,t in enumerate(b['targets']):
        agree.append({'target':t,'exact_grade_agreement':float(np.mean(ecdf[:,j]==grades_affine[:,j])),'mean_absolute_grade_difference':float(np.mean(abs(ecdf[:,j]-grades_affine[:,j]))),'status':'both arbitrary; neither is a recovered raw panel scale'})
    pd.DataFrame(agree).to_csv(OUT/'proxy_anchor_sensitivity.csv',index=False)
    pd.concat([raw[['beer']],pd.DataFrame(grades_affine,columns=b['targets'])],axis=1).to_csv(OUT/'predictions_oof_proxy_minmax_NOT_RAW.csv',index=False)
    ridge=pd.read_csv(OUT/'oof_Ridge.csv')[b['targets']].to_numpy()
    rowerr=np.mean((ridge-y)**2,axis=1)
    diagnostic=raw[['beer','tasting_category_fine']].copy();diagnostic['ridge_row_mse']=rowerr
    diagnostic['max_abs_stored_chemical']=np.nanmax(abs(x.to_numpy()),axis=1)
    diagnostic.sort_values('ridge_row_mse',ascending=False).to_csv(OUT/'ridge_outlier_diagnostic.csv',index=False)
    result={'ecdf_vs_affine_grade_exact_agreement':float(np.mean(ecdf==grades_affine)),
            'ecdf_vs_affine_grade_mean_abs_difference':float(np.mean(abs(ecdf-grades_affine))),
            'largest_ridge_error_beer':int(raw.beer.iloc[np.argmax(rowerr)]),
            'largest_ridge_error_mse_share':float(rowerr.max()/rowerr.sum()),
            'all_primary_predictions_finite':bool(np.isfinite(ridge).all())}
    (OUT/'supplemental_summary.json').write_text(json.dumps(result,indent=2))
    print(pd.DataFrame(rows).to_string(index=False));print(result)

if __name__=='__main__':main()
