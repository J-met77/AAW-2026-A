#!/usr/bin/python3
# AI-assisted development: DeepSeek Harness 0.2.1-rc.2; software attribution: DeepSeek Harness.
# Session routes: gpt-6.1-sol / deepseek-flash; date: 2026-10-23.
# Contributions and verification: paper/AI工具使用详情说明.md; no manual-review claim.
"""Reproducible Q1 audit, nested CV, predictions, scorecard interface (Python 3.9)."""
import os
for key in ['OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS', 'VECLIB_MAXIMUM_THREADS', 'NUMEXPR_NUM_THREADS']:
    os.environ[key] = '1'
import json
import re
import time
from pathlib import Path
import joblib
import numpy as np
import pandas as pd
import openpyxl
import sklearn
from scipy.stats import spearmanr
from sklearn.base import clone
from sklearn.compose import TransformedTargetRegressor
from sklearn.cross_decomposition import PLSRegression
from sklearn.dummy import DummyRegressor
from sklearn.ensemble import ExtraTreesRegressor
from sklearn.impute import SimpleImputer
from sklearn.linear_model import Ridge
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sklearn.model_selection import GridSearchCV, KFold, cross_val_predict
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from q1_interface import proxy_grades

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / '题目/初赛赛题/赛道A/附件'
OUT = ROOT / '赛道A-啤酒/output/q1'
OUT.mkdir(parents=True, exist_ok=True)
SEED = 20261023

def pipeline(est):
    return Pipeline([('imputer', SimpleImputer(strategy='median', add_indicator=True)),
                     ('scaler', StandardScaler()),
                     ('reg', TransformedTargetRegressor(regressor=est, transformer=StandardScaler()))])

def candidates():
    return {
      'Mean': (pipeline(DummyRegressor(strategy='mean')), {}),
      'Ridge': (pipeline(Ridge()), {'reg__regressor__alpha':[1., 10., 100., 1000.]}),
      'PLS': (pipeline(PLSRegression(scale=False, max_iter=500)), {'reg__regressor__n_components':[2, 5, 10]}),
      'ExtraTrees': (pipeline(ExtraTreesRegressor(n_estimators=120, min_samples_leaf=3, max_features=0.7, random_state=SEED, n_jobs=1)), {'reg__regressor__min_samples_leaf':[3, 8]})
    }

def score(est, x, y):
    # Denominator is fitted only to this training fold's labels, never validation labels.
    pred = est.predict(x)
    scale = est.named_steps['reg'].transformer_.scale_
    return -float(np.mean(((np.asarray(y)-pred)/scale)**2))

def metrics(y, pred, scale):
    return {'rmse':float(np.sqrt(mean_squared_error(y,pred))),
            'mae':float(mean_absolute_error(y,pred)),
            'macro_r2':float(r2_score(y,pred,multioutput='uniform_average')),
            'macro_spearman':float(np.nanmean([spearmanr(y[:,j],pred[:,j]).statistic if np.std(pred[:,j])>1e-12 else 0. for j in range(y.shape[1])])),
            'macro_nrmse':float(np.mean(np.sqrt(np.mean((y-pred)**2,axis=0))/scale))}

def main():
    start=time.time()
    # Read every cell of every attachment; metadata 2/5/6/7/8 is audit-only.
    csv={k:pd.read_csv(DATA/('%d.csv'%k)) for k in [1,2,4,5,6,7]}
    wb3=openpyxl.load_workbook(DATA/'3.xlsx',data_only=False)
    wb8=pd.read_excel(DATA/'8.xlsx',sheet_name=None)
    chem=csv[1]; panel=csv[4]
    assert chem.beer.is_unique and panel.beer.is_unique
    assert set(chem.beer)==set(panel.beer)==set(csv[7].beer)
    panel=panel.set_index('beer').loc[chem.beer].reset_index()
    assert chem.tasting_category_fine.equals(panel.tasting_category_fine)
    features=chem.columns[3:].tolist(); targets=panel.columns[3:].tolist()
    x=chem[features]; y=panel[targets].to_numpy(float)
    assert np.isfinite(y).all()
    scale=y.std(axis=0,ddof=0)
    summary_headers=[c.value for c in wb3['summary'][1]]
    aliases={'A_ester_fruity':'A_esters_fruity','F_ester_fruity':'F_esters_fruity','4vg':'X4vg'}
    mapping=[]
    for i,h in enumerate(summary_headers[1:-1],start=2):
        source=aliases.get(h,h); assert source in targets
        formula=wb3['summary'].cell(2,i).value
        intended=formula.replace('$AG$76','$AG$90') if h=='barnyard' else formula
        mapping.append({'summary_name':h,'target':source,'formula_as_supplied':formula,'intended_formula':intended})
    pd.DataFrame(mapping).to_csv(OUT/'target_mapping.csv',index=False)
    # Card-level acetaldehyde fields are absent from summary and trained panel data.
    card_missing=pd.DataFrame([{'card_field':'A_acetaldehyde','cell':'Q45','status':'unobserved_panel_label'}, {'card_field':'F_acetaldehyde','cell':'AG45','status':'unobserved_panel_label'}])
    card_missing.to_csv(OUT/'unobserved_card_targets.csv',index=False)
    # Exhaustively inspect mark-selection cells, not the printed numerical legends.
    marks={}
    for ws in wb3.worksheets[:-1]:
        marks[ws.title]=[(ws.cell(r,c).coordinate,str(ws.cell(r,c).value)) for r in [7,20,33,45,50,54,58,62,68,72,76,82,86,90,94] for c in [3,5,7,9,11,13,15,19,21,23,25,27,29,31] if ws.cell(r,c).value is not None]
    calibrated=wb8['Calibrated chemical dataset'].set_index('beer').loc[chem.beer]
    transform_rows=[]
    for f in calibrated.columns:
        if f not in features:continue
        raw=pd.to_numeric(calibrated[f],errors='coerce').to_numpy(); stored=x[f].to_numpy(); ok=(raw>0)&np.isfinite(raw)&np.isfinite(stored)
        logerr=np.median(np.abs(np.log10(raw[ok])-stored[ok])) if ok.any() else None
        ident=np.median(np.abs(raw[ok]-stored[ok])) if ok.any() else None
        transform_rows.append({'feature':f,'n_positive_pairs':int(ok.sum()),'median_abs_error_log10':logerr,'median_abs_error_identity':ident})
    pd.DataFrame(transform_rows).to_csv(OUT/'chemical_scale_audit.csv',index=False)
    audit={'seed':SEED,'python':os.sys.version,'sklearn':sklearn.__version__,
      'csv_shapes':{str(k):list(d.shape) for k,d in csv.items()},
      'xlsx8_sheets':{k:list(d.shape) for k,d in wb8.items()},
      'workbook3_sheets':wb3.sheetnames,'card_actual_marks':marks,
      'sample_key':'beer','all_ids_unique':bool(chem.beer.is_unique and panel.beer.is_unique),
      'rowwise_beer_alignment':bool(chem.beer.equals(csv[4].beer) and chem.beer.equals(csv[7].beer)),
      'beer_id_duplicate_counts':{str(k):int(csv[k].beer_id.duplicated().sum()) for k in [1,4,7]},
      'chemical_duplicate_rows':int(x.duplicated().sum()),'target_duplicate_rows':int(panel[targets].duplicated().sum()),
      'label_missing':int(panel[targets].isna().sum().sum()),'chemical_missing':int(x.isna().sum().sum()),
      'chemical_missing_by_column':{k:int(v) for k,v in x.isna().sum().items() if v},
      'forum_all_missing':csv[7].columns[csv[7].isna().all()].tolist(),
      'panel_target_mean_range':[float(y.mean(0).min()),float(y.mean(0).max())],
      'panel_target_sd_range':[float(scale.min()),float(scale.max())],
      'raw_scale_identifiable':False,'no_external_models_used':True}
    (OUT/'audit.json').write_text(json.dumps(audit,ensure_ascii=False,indent=2))
    pd.DataFrame({'target':targets,'mean':y.mean(0),'sd_population':scale,'min':y.min(0),'max':y.max(0),'unique':panel[targets].nunique().values}).to_csv(OUT/'target_distribution.csv',index=False)
    outer=list(KFold(5,shuffle=True,random_state=SEED).split(x))
    models=candidates(); oofs={k:np.zeros_like(y) for k in models}; selected=np.zeros_like(y)
    folds=[]; tuning=[]; winners=[]; fold_id=np.zeros(len(x),dtype=int)
    for fold,(tr,te) in enumerate(outer,1):
        fold_id[te]=fold
        choices={}
        for name,(base,grid) in models.items():
            search=GridSearchCV(base,grid,scoring=score,cv=KFold(3,shuffle=True,random_state=SEED+fold),n_jobs=1,refit=True,error_score='raise')
            search.fit(x.iloc[tr],y[tr]); pred=search.predict(x.iloc[te]);oofs[name][te]=pred
            choices[name]=search
            met=metrics(y[te],pred,y[tr].std(0))
            folds.append(dict(model=name,fold=fold,n_train=len(tr),n_test=len(te),**met))
            tuning.append({'fold':fold,'model':name,'best_params':search.best_params_,'inner_neg_standardized_mse':search.best_score_})
            print('fold',fold,name,met,'params',search.best_params_,flush=True)
        name=max(choices,key=lambda n:choices[n].best_score_)
        selected[te]=oofs[name][te];winners.append(name)
    oofs['NestedSelector']=selected
    pd.DataFrame(folds).to_csv(OUT/'fold_metrics.csv',index=False)
    (OUT/'tuning.json').write_text(json.dumps(tuning,indent=2))
    pd.DataFrame({'beer':chem.beer,'outer_fold':fold_id}).to_csv(OUT/'cv_folds.csv',index=False)
    allmetrics=[]
    rng=np.random.RandomState(SEED)
    for name,pred in oofs.items():
        m=metrics(y,pred,scale)
        boot=[]
        for b in range(500):
            idx=rng.randint(0,len(y),len(y));boot.append(np.mean(np.sqrt(np.mean((y[idx]-pred[idx])**2,axis=0))/scale))
        m.update(nrmse_ci_low=float(np.quantile(boot,.025)),nrmse_ci_high=float(np.quantile(boot,.975)),model=name,evaluation='outer_5fold_oof')
        allmetrics.append(m)
        pd.concat([chem[['beer','beer_id','tasting_category_fine']],pd.DataFrame(pred,columns=targets)],axis=1).to_csv(OUT/('oof_%s.csv'%name),index=False)
    pd.DataFrame(allmetrics).to_csv(OUT/'metrics.csv',index=False)
    per=[]
    for name,pred in oofs.items():
        for j,t in enumerate(targets):
            per.append({'model':name,'target':t,'rmse':float(np.sqrt(mean_squared_error(y[:,j],pred[:,j]))),'mae':float(mean_absolute_error(y[:,j],pred[:,j])),'r2':float(r2_score(y[:,j],pred[:,j])),'spearman':float(spearmanr(y[:,j],pred[:,j]).statistic) if np.std(pred[:,j])>1e-12 else 0.,'nrmse':float(np.sqrt(mean_squared_error(y[:,j],pred[:,j]))/scale[j])})
    pd.DataFrame(per).to_csv(OUT/'per_target_metrics.csv',index=False)
    # Full-data inner CV chooses final deployment estimator; its training predictions are not CV results.
    final_searches={}
    for name,(base,grid) in models.items():
        search=GridSearchCV(base,grid,scoring=score,cv=KFold(3,shuffle=True,random_state=SEED+100),n_jobs=1,refit=True,error_score='raise').fit(x,y)
        final_searches[name]=search
    final_name=max(final_searches,key=lambda n:final_searches[n].best_score_)
    final=final_searches[final_name].best_estimator_
    bundle={'model':final,'features':features,'targets':targets,'seed':SEED,'model_name':final_name,'label_scale':'attachment4_continuous_standardized_not_raw_0_6','label_reference':{t:np.sort(y[:,j]) for j,t in enumerate(targets)},'summary_mapping':mapping}
    joblib.dump(bundle,OUT/'model.joblib',compress=3)
    fitted=final.predict(x)
    metadata=chem[['beer','beer_id','tasting_category_fine']]
    pd.concat([metadata,pd.DataFrame(fitted,columns=targets)],axis=1).to_csv(OUT/'predictions_fitted_standardized.csv',index=False)
    # OOF model selector predictions are preferred for the known 250 beers.
    pd.concat([metadata,pd.DataFrame(selected,columns=targets)],axis=1).to_csv(OUT/'predictions_oof_standardized.csv',index=False)
    # Bin thresholds in OOF outputs learned ONLY from outer training labels.
    oof_proxy=np.empty_like(selected,dtype=int)
    for tr,te in outer:
        for j in range(len(targets)):
            ref=np.sort(y[tr,j]);v=selected[te,j]
            p=(np.searchsorted(ref,v,'left')+np.searchsorted(ref,v,'right'))/(2.*len(ref))
            oof_proxy[te,j]=np.clip(np.floor(7*p),0,6)
    pd.concat([metadata,pd.DataFrame(oof_proxy,columns=targets)],axis=1).to_csv(OUT/'predictions_oof_proxy_0_6.csv',index=False)
    # Single repeat perturbation of the final specification (not a new unbiased selector).
    sensitive=[]
    repeatcv=list(KFold(5,shuffle=True,random_state=SEED+1).split(x))
    repeatpred=cross_val_predict(clone(final),x,y,cv=repeatcv,n_jobs=1)
    sensitive.append(dict(scenario='second_seed_fixed_final_specification',**metrics(y,repeatpred,scale)))
    noagg=[f for f in features if f not in ['esters_sum','aroma_hops_sum','acids_sum','sulfur_sum']]
    pred_noagg=cross_val_predict(clone(final),x[noagg],y,cv=outer,n_jobs=1)
    sensitive.append(dict(scenario='drop_four_chemical_aggregates_fixed_final_specification',**metrics(y,pred_noagg,scale)))
    # Joint label-row permutation keeps multivariate target dependence; negative control only.
    yp=y[np.random.RandomState(SEED+2).permutation(len(y))]
    nullpred=cross_val_predict(pipeline(Ridge(alpha=100.)),x,yp,cv=outer,n_jobs=1)
    sensitive.append(dict(scenario='permuted_label_rows_ridge_alpha100_negative_control',**metrics(yp,nullpred,scale)))
    # Hold all template beers out together; no example contributes to fitting/tuning.
    example_ids=[int(s.split('_')[1]) for s in wb3.sheetnames if s.startswith('beer_')]
    te=np.flatnonzero(chem.beer.isin(example_ids));tr=np.flatnonzero(~chem.beer.isin(example_ids))
    searches={}
    for name,(base,grid) in models.items():
        searches[name]=GridSearchCV(base,grid,scoring=score,cv=KFold(3,shuffle=True,random_state=SEED+200),n_jobs=1,refit=True,error_score='raise').fit(x.iloc[tr],y[tr])
    held_name=max(searches,key=lambda n:searches[n].best_score_); held=searches[held_name].predict(x.iloc[te])
    sensitive.append(dict(scenario='all_12_template_beers_held_out_together',**metrics(y[te],held,y[tr].std(0))))
    pd.concat([metadata.iloc[te].reset_index(drop=True),pd.DataFrame(held,columns=targets)],axis=1).sort_values('beer').to_csv(OUT/'examples12_holdout_standardized.csv',index=False)
    pd.DataFrame(sensitive).to_csv(OUT/'sensitivity.csv',index=False)
    # Export exact supplied summary schema but never copy its erroneous barnyard formula.
    std_summary=pd.DataFrame({'Beer':chem.beer})
    proxy_summary=pd.DataFrame({'Beer':chem.beer})
    raw_summary=pd.DataFrame({'Beer':chem.beer})
    for row in mapping:
        j=targets.index(row['target']);h=row['summary_name']
        std_summary[h]=selected[:,j];proxy_summary[h]=oof_proxy[:,j];raw_summary[h]=np.nan
    std_summary['comments']='OUTER-FOLD prediction; standardized units, not raw 0-6'
    proxy_summary['comments']='ASSUMPTION ONLY: train-fold ECDF seven-bin rank grade; NOT original score'
    raw_summary['comments']='NA: original 0-6 scale unidentifiable from supplied blank cards and standardized labels'
    for label,df in [('standardized',std_summary),('proxy_0_6',proxy_summary),('raw_0_6_unidentifiable',raw_summary)]:
        df.sort_values('Beer').to_csv(OUT/('summary_%s_all250.csv'%label),index=False)
        df[df.Beer.isin(example_ids)].sort_values('Beer').to_csv(OUT/('summary_%s_examples12.csv'%label),index=False)
    with pd.ExcelWriter(OUT/'summary_outputs.xlsx',engine='openpyxl') as writer:
        std_summary[std_summary.Beer.isin(example_ids)].sort_values('Beer').to_excel(writer,sheet_name='summary_standardized',index=False)
        proxy_summary[proxy_summary.Beer.isin(example_ids)].sort_values('Beer').to_excel(writer,sheet_name='summary_proxy_NOT_RAW',index=False)
        raw_summary[raw_summary.Beer.isin(example_ids)].sort_values('Beer').to_excel(writer,sheet_name='summary_raw_unidentifiable',index=False)
        pd.DataFrame(mapping).to_excel(writer,sheet_name='column_mapping',index=False)
        card_missing.to_excel(writer,sheet_name='unobserved_card_targets',index=False)
    # Training-fold residual quantiles: descriptive marginal OOF errors, NOT calibrated confidence bands.
    intervals=[]
    for j,t in enumerate(targets):
        err=np.abs(y[:,j]-selected[:,j]);intervals.append({'target':t,'oof_abs_error_q90':float(np.quantile(err,.9)),'interpretation':'descriptive OOF error; not independently calibrated conformal guarantee'})
    pd.DataFrame(intervals).to_csv(OUT/'uncertainty_descriptive.csv',index=False)
    # Population differences and correlated labels do not constitute independent repetitions.
    result={'final_model':final_name,'final_params':final_searches[final_name].best_params_,'final_inner_cv_scores':{n:float(s.best_score_) for n,s in final_searches.items()},'outer_winners':winners,'example_holdout_model':held_name,'n_examples':len(te),'runtime_seconds':time.time()-start,'features':len(features),'targets':len(targets),'feature_columns':features,'target_columns':targets}
    (OUT/'run_summary.json').write_text(json.dumps(result,ensure_ascii=False,indent=2))
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    mm=pd.DataFrame(allmetrics)
    fig,ax=plt.subplots(figsize=(7,4));ax.bar(mm.model,mm.macro_nrmse,color=['#94a3b8','#2563eb','#0891b2','#059669','#7c3aed']);ax.axhline(1,color='black',ls='--',lw=.8);ax.set_ylabel('Macro normalized RMSE (OOF)');ax.tick_params(axis='x',rotation=15);fig.tight_layout();fig.savefig(OUT/'cv_comparison.png',dpi=180);plt.close(fig)
    p=pd.DataFrame(per);p=p[p.model=='NestedSelector'].sort_values('r2')
    fig,ax=plt.subplots(figsize=(8,11));ax.barh(p.target,p.r2,color='#2563eb');ax.axvline(0,color='black',lw=.8);ax.set_xlabel('Nested selector outer-fold R2');ax.tick_params(axis='y',labelsize=7);fig.tight_layout();fig.savefig(OUT/'target_r2.png',dpi=180);plt.close(fig)
    print('DONE',json.dumps({k:v for k,v in result.items() if k not in ['feature_columns','target_columns']},ensure_ascii=False),flush=True)

if __name__=='__main__':
    main()
