#!/usr/bin/python3
"""Independent numerical/role/API replay of Q1 artifacts; no retraining search.
AI-assisted implementation: DeepSeek Harness / gpt-6.1-sol, 2026-10-23.
"""
import os
for _key in ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS',
             'VECLIB_MAXIMUM_THREADS', 'NUMEXPR_NUM_THREADS'):
    os.environ[_key] = '1'
import argparse
import hashlib
import json
import math
from pathlib import Path
import joblib
import numpy as np
import pandas as pd
from scipy.spatial.distance import cdist
from sklearn.model_selection import GroupKFold, KFold
import q1_models
from q1_interface_v2 import predict_profiles, predict_intervals

ROOT=Path(__file__).resolve().parents[3]
DEFAULT=ROOT/'赛道A-啤酒/output/research_v2/q1'
EXPECTED='640a7fc1358b7b29383eef662b9b4d7bc993708601ef186be262856a5aa7a524'


def sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def close(a,b):
    assert np.allclose(a,b,rtol=1e-9,atol=1e-11,equal_nan=True), 'numeric replay mismatch'


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--out',default=str(DEFAULT));args=parser.parse_args()
    out=Path(args.out).resolve();assert out==DEFAULT or DEFAULT in out.parents
    checks={}
    def checked(name, detail=True):checks[name]=detail
    protocol_path=ROOT/'赛道A-啤酒/code/research_v2/protocol.json'
    assert sha(protocol_path)==EXPECTED
    protocol=json.loads(protocol_path.read_text())
    baseline=json.loads((ROOT/'赛道A-啤酒/output/research_v2/baseline_manifest.json').read_text())['files']
    assert all(sha(ROOT/p)==h for p,h in baseline.items())
    checked('protected_v1_official_and_paper_unchanged',len(baseline))
    chem=pd.read_csv(ROOT/'题目/初赛赛题/赛道A/附件/1.csv')
    panel=pd.read_csv(ROOT/'题目/初赛赛题/赛道A/附件/4.csv').set_index('beer').loc[chem.beer]
    features=list(chem.columns[3:]);targets=list(panel.columns[2:])
    x=chem[features];y=panel[targets].to_numpy(float);beer=chem.beer.to_numpy()
    z=np.load(out/'predictions.npz',allow_pickle=False)
    assert np.array_equal(z['beer'],beer) and list(z['targets'])==targets
    close(z['y'],y)
    model_names=list(z['model_names']);pred=dict(zip(model_names,z['predictions']))
    folds=pd.read_csv(ROOT/'赛道A-啤酒/output/q1/cv_folds.csv').set_index('beer').loc[beer].outer_fold.to_numpy(int)
    assert np.array_equal(folds,z['fold_id'])
    assert np.isfinite(z['predictions']).all()
    checked('all_250_beer_aligned_exact_v1_folds_and_finite_predictions')
    roles=pd.read_csv(out/'role_membership.csv')
    tuning=pd.read_csv(out/'tuning.csv');selection=pd.read_csv(out/'selection.csv')
    table=pd.read_csv(out/'metrics.csv').set_index('model')
    fold_metrics=pd.read_csv(out/'fold_metrics.csv')
    def role(context,fold,name,inner=0):
        a=roles[(roles.context==context)&(roles.outer_fold==fold)&(roles.role==name)&(roles.inner_fold==inner)]
        a=a.sort_values('position');idx=a.row_index.to_numpy(int)
        assert np.array_equal(a.beer.to_numpy(),beer[idx]);return idx
    def inspect_fit(b,idx):
        m=b['model'];names=list(m.named_steps['columns'].names)
        assert not set(names)&set(protocol['q1_forbidden_predictors'])
        if b['candidate']=='NoAggregateET':assert not set(names)&set(protocol['q1']['drop_aggregates'])
        else:assert names==features
        xx=x.iloc[idx][names].to_numpy(float)
        close(m.named_steps['imputer'].statistics_,np.nanmedian(xx,axis=0))
        assert m.named_steps['imputer'].add_indicator
        close(m.named_steps['reg'].transformer_.mean_,y[idx].mean(axis=0))
        close(m.named_steps['reg'].transformer_.var_,y[idx].var(axis=0))
        filled=m.named_steps['imputer'].transform(xx)
        engineered=m.named_steps['chemistry'].transform(filled)
        close(m.named_steps['scaler'].mean_,engineered.mean(axis=0))
        assert np.array_equal(b['training_beer'],beer[idx])
        if b['candidate']=='ChemET':
            expected=np.column_stack([filled]+[filled[:,names.index(a)]-filled[:,names.index(c)] for a,c in protocol['q1']['chemistry_pairs']])
            close(engineered,expected)
        if b['candidate']!='Mean':
            reg=m.named_steps['reg'].regressor_
            forests=reg.estimators_ if b['candidate'] in ('GroupedET','IndividualET') else [reg]
            assert len(forests)==({'GroupedET':3,'IndividualET':50}.get(b['candidate'],1))
            for forest in forests:
                assert forest.n_estimators==120 and forest.n_jobs==1 and forest.max_features==.7
                assert forest.min_samples_leaf==b['leaf'] and forest.random_state==20261023
    def inner_roles(context,fold,idx,seed):
        for f,(it,iv) in enumerate(KFold(3,shuffle=True,random_state=seed).split(idx),1):
            assert np.array_equal(role(context,fold,'inner_train',f),idx[it])
            assert np.array_equal(role(context,fold,'inner_validation',f),idx[iv])
    outer_bundles={}
    expected_interval_center=np.zeros_like(y);expected_lower=np.zeros_like(y);expected_upper=np.zeros_like(y)
    qtable=pd.read_csv(out/'calibration_quantiles.csv')
    caltable=pd.read_csv(out/'calibration_residuals.csv')
    ood_rows=pd.read_csv(out/'ood_diagnostics.csv').set_index('row_index')
    coverage=(y>=z['interval_lower'])&(y<=z['interval_upper'])
    for fold in range(1,6):
        tr=np.flatnonzero(folds!=fold);te=np.flatnonzero(folds==fold)
        assert np.array_equal(role('main',fold,'outer_train'),tr)
        assert np.array_equal(role('main',fold,'outer_test'),te)
        inner_roles('main',fold,tr,20261023+fold)
        scale=y[tr].std(axis=0,ddof=0);close(z['train_sd'][fold-1],scale)
        for name,p in pred.items():
            nrmse=np.mean(np.sqrt(np.mean((y[te]-p[te])**2,axis=0))/scale)
            row=fold_metrics[(fold_metrics.model==name)&(fold_metrics.outer_fold==fold)].iloc[0]
            close(row.macro_nrmse,nrmse)
        selection_row=selection[(selection.context=='main')&(selection.outer_fold==fold)&selection.selected].iloc[0]
        close(pred['NestedSelector'][te],pred[selection_row.candidate][te])
        b=joblib.load(out/('outer_model_%d.joblib'%fold));outer_bundles[fold]=b
        inspect_fit(b,tr)
        close(b['model'].predict(x.iloc[te]),pred['NestedSelector'][te])
        # Reconstruct unsupervised OOD reference independently.
        a=x.iloc[tr].to_numpy(float);median=np.nanmedian(a,axis=0)
        q=np.nanquantile(a,[.25,.75],axis=0);s=(q[1]-q[0])/1.349;sd=np.nanstd(a,axis=0)
        s=np.where(np.isfinite(s)&(s>1e-12),s,np.where(np.isfinite(sd)&(sd>1e-12),sd,1.))
        close(b['ood'].median,median);close(b['ood'].robust_scale,s)
        trainz=b['ood'].nn_pipeline.transform(x.iloc[tr]);d=cdist(trainz,trainz);np.fill_diagonal(d,np.inf)
        threshold=np.quantile(d.min(axis=1),.95);close(b['ood'].nn_threshold,threshold)
        dx=cdist(b['ood'].nn_pipeline.transform(x.iloc[te]),trainz).min(axis=1)
        ax=x.iloc[te].to_numpy(float);filled=np.where(np.isnan(ax),median,ax)
        maxz=np.abs((filled-median)/s).max(axis=1)
        expected_flag=(maxz>5.)|(dx>threshold)
        assert np.array_equal(ood_rows.loc[te].ood_flag.to_numpy(bool),expected_flag)
        close(ood_rows.loc[te].nn_distance,dx)
        order=np.random.RandomState(20261023+1000+fold).permutation(tr)
        proper,cal=order[:160],order[160:]
        assert np.array_equal(role('calibration',fold,'proper_train'),proper)
        assert np.array_equal(role('calibration',fold,'calibration'),cal)
        assert len(set(proper)&set(cal))==0 and len(set(order)&set(te))==0
        inner_roles('calibration',fold,proper,20261023+fold)
        c=joblib.load(out/('calibrator_%d.joblib'%fold));inspect_fit(c,proper)
        assert c['role']=='proper160_cal40_interval' and np.array_equal(c['calibration_beer'],beer[cal])
        cp=c['model'].predict(x.iloc[cal]);res=np.abs(y[cal]-cp)
        k=math.ceil(41*.9);cq=np.sort(res,axis=0)[k-1]
        close(c['calibration_predictions'],cp);close(c['calibration_abs_residual'],res);close(c['q'],cq)
        cqcsv=qtable[qtable.outer_fold==fold].set_index('target').loc[targets]
        close(cqcsv.q,cq);assert (cqcsv.order_k==37).all()
        csv= caltable[caltable.outer_fold==fold]
        for calpos in range(40):
            rows=csv[csv.cal_position==calpos].set_index('target').loc[targets]
            assert (rows.beer==beer[cal[calpos]]).all()
            close(rows.observed,y[cal[calpos]]);close(rows.prediction,cp[calpos]);close(rows.abs_residual,res[calpos])
        center=c['model'].predict(x.iloc[te]);expected_interval_center[te]=center
        expected_lower[te]=center-cq;expected_upper[te]=center+cq
        api=predict_intervals(chem.iloc[te],calibrator_id=fold,model_dir=out)
        close(api['center'],center);close(api['lower'],center-cq);close(api['upper'],center+cq)
        assert api['center'].index.equals(chem.iloc[te].index)
    close(expected_interval_center,z['interval_center']);close(expected_lower,z['interval_lower']);close(expected_upper,z['interval_upper'])
    it=pd.read_csv(out/'interval_per_target.csv').set_index('target').loc[targets]
    close(it.coverage,coverage.mean(axis=0));close(it.mean_width,(z['interval_upper']-z['interval_lower']).mean(axis=0))
    checked('all_outer_inner_proper_calibration_roles_exact_and_disjoint')
    checked('persisted_model_training_statistics_and_forest_specs')
    checked('all_5_calibrators_residual_quantiles_coverage_and_api_replay')
    checked('training_only_ood_robust_z_and_loo_nearest_neighbor_recomputed')
    # Candidate/leaf tie and negative standardized-MSE arithmetic.
    for (context,fold),a in tuning.groupby(['context','outer_fold'],sort=False):
        candidates=[]
        for name,g in a.groupby('candidate',sort=False):
            mean=g.groupby('leaf').score.mean()
            maxscore=mean.max();leaves=[int(i) for i,v in mean.items() if maxscore-v<=1e-12]
            leaf=8 if 8 in leaves else min(leaves)
            sr=selection[(selection.context==context)&(selection.outer_fold==fold)&(selection.candidate==name)].iloc[0]
            assert int(sr.leaf)==leaf;close(sr.score,mean.loc[leaf])
            candidates.append((name,float(mean.loc[leaf])))
        high=max(v for _,v in candidates)
        eligible=[name for name,v in candidates if high-v<=1e-12]
        winner=min(eligible,key=protocol['q1']['tie_order'].index)
        assert selection[(selection.context==context)&(selection.outer_fold==fold)&selection.selected].candidate.tolist()==[winner]
    checked('all_inner_score_means_shared_leaf_and_deterministic_selection_rules')
    for name,p in pred.items():
        expected=np.mean([np.mean(np.sqrt(np.mean((y[folds==f]-p[folds==f])**2,axis=0))/y[folds!=f].std(axis=0)) for f in range(1,6)])
        close(table.loc[name,'primary_fold_macro_nrmse'],expected)
        close(table.loc[name,'legacy_pooled_macro_nrmse'],np.mean(np.sqrt(np.mean((y-p)**2,axis=0))/y.std(axis=0)))
        close(table.loc[name,'rmse'],np.sqrt(np.mean((y-p)**2)))
        close(table.loc[name,'mae'],np.abs(y-p).mean())
    close(pred['JointET'],pred['LegacyExtraTrees'])
    checked('all_candidate_primary_secondary_metrics_recomputed_and_joint_matches_v1')
    # Missingness is deterministically replayed from training-only anchor probabilities.
    missing=np.load(out/'missingness.npz',allow_pickle=False)
    ms=pd.read_csv(out/'missingness_fold.csv')
    for pos,(fold,mi,ri,base,derived) in enumerate(missing['specs']):
        fold,mi,ri,base,derived=map(int,(fold,mi,ri,base,derived))
        rate=protocol['q1']['missingness']['rates'][ri];mechanism=['MCAR','MAR'][mi]
        assert derived==base+100*fold+10000*(mi*3+ri)
        tr=np.flatnonzero(folds!=fold);te=np.flatnonzero(folds==fold)
        original=x.iloc[te].to_numpy(float);obs=np.isfinite(original)
        anchor=features.index('ethanol..v.v.');threshold=float(x.iloc[tr].iloc[:,anchor].median())
        high_fraction=float((x.iloc[tr].iloc[:,anchor]>threshold).mean())
        low=rate/(1+2*high_fraction) if mechanism=='MAR' else rate
        high=3*low if mechanism=='MAR' else rate
        prob=np.where(x.iloc[te].iloc[:,anchor].to_numpy()>threshold,high,low)[:,None]
        mask=(np.random.RandomState(derived).uniform(size=original.shape)<prob)&obs
        if mechanism=='MAR':mask[:,anchor]=False
        assert np.array_equal(mask,missing['masks'][pos]) and not (mask&~obs).any()
        row=ms[(ms.outer_fold==fold)&(ms.mechanism==mechanism)&(ms.rate==rate)&(ms.base_seed==base)].iloc[0]
        assert int(row.masked_cells)==mask.sum();close(row.low_probability,low);close(row.high_probability,high)
        modified=original.copy();modified[mask]=np.nan
        pp=outer_bundles[fold]['model'].predict(pd.DataFrame(modified,index=x.index[te],columns=features))
        close(pp,missing['predictions'][pos])
        close(row.macro_nrmse,np.mean(np.sqrt(np.mean((y[te]-pp)**2,axis=0))/y[tr].std(axis=0)))
    checked('all_90_missingness_masks_seeds_predictions_and_fold_metrics_replayed')
    # Fixed style-group membership and full250 fit are isolated from main evaluation.
    for f,(tr,te) in enumerate(GroupKFold(5).split(x,y,chem.tasting_category_fine),1):
        assert not set(chem.tasting_category_fine.iloc[tr])&set(chem.tasting_category_fine.iloc[te])
        assert np.array_equal(role('style_extrapolation',f,'train'),tr)
        assert np.array_equal(role('style_extrapolation',f,'test'),te)
    checked('style_extrapolation_has_disjoint_fine_styles_all_five_folds')
    allidx=np.arange(250);assert np.array_equal(role('deployment',0,'full_train'),allidx)
    inner_roles('deployment',0,allidx,20261023+100)
    full=joblib.load(out/'point_model.joblib');inspect_fit(full,allidx)
    fitted=pd.read_csv(out/'predictions_fitted_processed.csv')
    close(predict_profiles(chem,model_path=out/'point_model.joblib'),fitted[targets])
    try:predict_profiles(chem.drop(columns=features[0]),model_path=out/'point_model.joblib')
    except ValueError:pass
    else:raise AssertionError('Missing-column API must reject')
    bad=chem.head(1).copy();bad.loc[bad.index[0],features[0]]=np.inf
    try:predict_profiles(bad,model_path=out/'point_model.joblib')
    except ValueError:pass
    else:raise AssertionError('Infinite input API must reject')
    try:predict_profiles(chem.head(1),model_path=out/'calibrator_1.joblib')
    except ValueError:pass
    else:raise AssertionError('Point API must reject interval-role bundle')
    checked('fresh_joblib_loading_full_point_api_error_handling_and_role_separation')
    raw=pd.read_csv(out/'original_raw_0_6_UNIDENTIFIABLE.csv')
    assert raw[targets].isna().all().all()
    checked('raw_0_6_outputs_all_NA')
    groups=pd.read_csv(out/'target_groups.csv')
    assert sorted(groups.target)==sorted(targets) and groups.target.is_unique
    checked('five_report_groups_partition_all_50_targets')
    manifest=json.loads((out/'run_manifest.json').read_text())
    assert manifest['protocol_sha256']==EXPECTED
    for p,h in manifest['input_sha256'].items():assert sha(ROOT/p)==h
    for p,h in manifest['source_sha256'].items():assert sha(ROOT/p)==h
    for name,h in manifest['scientific_artifact_sha256'].items():assert sha(out/name)==h
    checked('source_input_protocol_and_scientific_artifact_hashes_match')
    result={'passed':True,'checks':checks,'n_checks':len(checks),'protocol_sha256':EXPECTED,
            'main_primary':float(table.loc['NestedSelector','primary_fold_macro_nrmse']),
            'interval_marginal_coverage':float(coverage.mean()),
            'not_a_claim':'Numerical/role checks do not establish raw-score recovery, external validation or joint/OOD coverage.'}
    (out/'validation.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps(result,ensure_ascii=False,indent=2))


if __name__=='__main__':main()
