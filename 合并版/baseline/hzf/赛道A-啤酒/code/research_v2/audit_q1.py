#!/usr/bin/python3
"""Independent Q1 arithmetic, trained-state replay and isolation audit.
Does not call q1_research, make_model, selection_score or author validate.
"""
import math
import json
import numpy as np
import pandas as pd
import joblib
from scipy.spatial.distance import cdist
from sklearn.model_selection import KFold, GroupKFold
from audit_common import OUT, CODE, SEED, PROTOCOL, EXPECTED_PROTOCOL, inputs, metrics, nrmse, verify_manifest


def trained_state(c, b, x, y, tr, beer, label):
    model = b['model']
    c.equal(label + '/training_beer', b['training_beer'], beer[tr])
    c.check(label + '/protocol_and_features', b['protocol_sha256'] == EXPECTED_PROTOCOL and not set(b['features']) & {'beer','beer_id','tasting_category_fine'})
    names = list(model.named_steps['columns'].names)
    expected_names = [f for f in x.columns if b['candidate'] != 'NoAggregateET' or f not in PROTOCOL['q1']['drop_aggregates']]
    c.equal(label + '/predictor_set', names, expected_names)
    raw = x.loc[:, names].to_numpy(float)[tr]
    median = np.nanmedian(raw, axis=0)
    imputer = model.named_steps['imputer']
    c.equal(label + '/train_only_median', imputer.statistics_, median)
    indicator = np.flatnonzero(np.isnan(raw).any(axis=0))
    c.equal(label + '/train_only_indicator_columns', imputer.indicator_.features_, indicator)
    filled = np.where(np.isnan(raw), median, raw)
    transformed = np.column_stack([filled, np.isnan(raw)[:,indicator]])
    if b['candidate'] == 'ChemET':
        transformed = np.column_stack([transformed] + [filled[:,names.index(a)]-filled[:,names.index(d)] for a,d in PROTOCOL['q1']['chemistry_pairs']])
    c.equal(label + '/train_only_X_center', model.named_steps['scaler'].mean_, transformed.mean(0))
    c.equal(label + '/train_only_X_variance', model.named_steps['scaler'].var_, transformed.var(0))
    target_scaler = model.named_steps['reg'].transformer_
    c.equal(label + '/train_only_Y_center', target_scaler.mean_, y[tr].mean(0))
    c.equal(label + '/train_only_Y_variance', target_scaler.var_, y[tr].var(0))
    reg = model.named_steps['reg'].regressor_
    forests = reg.estimators_ if b['candidate'] in ['GroupedET','IndividualET'] else [reg]
    if b['candidate'] != 'Mean':
        c.check(label + '/frozen_forest_settings', all(f.n_estimators == 120 and f.min_samples_leaf == b['leaf'] and f.max_features == .7 and f.random_state == SEED and f.n_jobs == 1 for f in forests))


def ood(xtrain, xtest):
    a, test = xtrain.to_numpy(float), xtest.to_numpy(float)
    median = np.nanmedian(a, axis=0)
    q = np.nanquantile(a, [.25,.75], axis=0)
    scale = (q[1]-q[0])/1.349
    sd = np.nanstd(a, axis=0)
    bad = ~np.isfinite(scale) | (scale <= 1e-12)
    scale = np.where(bad, np.where(np.isfinite(sd) & (sd > 1e-12),sd,1.),scale)
    z = np.abs((np.where(np.isnan(test),median,test)-median)/scale)
    indicator = np.flatnonzero(np.isnan(a).any(axis=0))
    trainfilled = np.column_stack([np.where(np.isnan(a),median,a),np.isnan(a)[:,indicator]])
    testfilled = np.column_stack([np.where(np.isnan(test),median,test),np.isnan(test)[:,indicator]])
    center, std = trainfilled.mean(0), trainfilled.std(0)
    std = np.where(std > 0,std,1.)
    zz, tt = (trainfilled-center)/std,(testfilled-center)/std
    dd = cdist(zz,zz);np.fill_diagonal(dd,np.inf)
    threshold = np.quantile(dd.min(1),.95)
    nn = cdist(tt,zz).min(1)
    return dict(robust_max_abs_z=z.max(1),robust_z_exceed_count=(z>5).sum(1),nn_distance=nn,
                nn_threshold=np.repeat(threshold,len(test)),robust_flag=z.max(1)>5,nn_flag=nn>threshold,
                ood_flag=(z.max(1)>5)|(nn>threshold),missing_count=np.isnan(test).sum(1)),median,scale


def run(c):
    verify_manifest(c,'q1')
    chem,panel,features,targets = inputs()
    x,y,beer = chem[features],panel[targets].to_numpy(float),chem.beer.to_numpy()
    base=OUT/'q1'; spec=PROTOCOL['q1']
    z=np.load(base/'predictions.npz',allow_pickle=False)
    fold=pd.read_csv(OUT.parent/'q1/cv_folds.csv').set_index('beer').loc[beer].outer_fold.to_numpy(int)
    c.equal('legacy_exact_outer_membership',z['fold_id'],fold)
    c.equal('artifact_true_Y_and_order',z['y'],y)
    c.equal('artifact_beer_order',z['beer'],beer)
    c.equal('artifact_target_order',z['targets'],targets)
    names=z['model_names'].tolist(); pp=dict(zip(names,z['predictions']))
    expected_names=[r['id'] for r in spec['candidates']]+['NestedSelector','LegacyExtraTrees','LegacyNestedSelector']
    c.equal('all_frozen_candidates_and_controls_present',names,expected_names)
    expected_roles=[]
    def roles(context,f,role,ix,inner=0):
        for position,k in enumerate(ix):
            expected_roles.append(dict(context=context,outer_fold=f,inner_fold=inner,role=role,position=position,row_index=int(k),beer=int(beer[k])))
    contexts=[]
    models={}; folds=[]; target_folds=[]; group_folds=[]
    groups={}
    for name,fields in spec['report_groups'].items():
        if isinstance(fields,str): fields=[t for t in targets if t.startswith('A_' if name=='Aroma' else 'F_')]
        groups[name]=[targets.index(t) for t in fields]
    c.check('report_groups_partition50',sorted(j for ix in groups.values() for j in ix)==list(range(50)))
    cal_expected=[];quant_expected=[];ood_expected=[];scales=[]
    coverage=(y>=z['interval_lower'])&(y<=z['interval_upper']);width=z['interval_upper']-z['interval_lower']
    for f in range(1,6):
        tr,te=np.flatnonzero(fold!=f),np.flatnonzero(fold==f)
        sd=y[tr].std(0);scales.append(sd)
        roles('main',f,'outer_train',tr);roles('main',f,'outer_test',te)
        contexts.append(('main',f,tr,SEED+f))
        b=joblib.load(base/('outer_model_%d.joblib'%f));models[f]=b['model']
        trained_state(c,b,x,y,tr,beer,'outer%d'%f)
        c.equal('outer%d/saved_model_OOF_replay'%f,b['model'].predict(x.iloc[te]),pp['NestedSelector'][te])
        c.equal('outer%d/winner_candidate_predictions'%f,pp[b['candidate']][te],pp['NestedSelector'][te])
        c.equal('outer%d/training_mean_baseline'%f,pp['Mean'][te],np.tile(y[tr].mean(0),(len(te),1)))
        order=np.random.RandomState(SEED+1000+f).permutation(tr);proper,cal=order[:160],order[160:]
        roles('calibration',f,'proper_train',proper);roles('calibration',f,'calibration',cal);roles('calibration',f,'outer_test',te)
        contexts.append(('calibration',f,proper,SEED+f))
        bcal=joblib.load(base/('calibrator_%d.joblib'%f))
        trained_state(c,bcal,x,y,proper,beer,'calibrator%d'%f)
        c.equal('calibrator%d/calibration_beer'%f,bcal['calibration_beer'],beer[cal])
        c.check('calibrator%d/three_roles_disjoint'%f,set(beer[proper]).isdisjoint(beer[cal]) and set(beer[te]).isdisjoint(beer[tr]) and len(proper)==160 and len(cal)==40)
        cp=bcal['model'].predict(x.iloc[cal]);residual=np.abs(y[cal]-cp)
        k=int(math.ceil((len(cal)+1)*.9));q=np.sort(residual,axis=0)[k-1]
        c.equal('calibrator%d/calibration_predictions'%f,bcal['calibration_predictions'],cp)
        c.equal('calibrator%d/calibration_residuals'%f,bcal['calibration_abs_residual'],residual)
        c.equal('calibrator%d/finite_sample_order37'%f,bcal['q'],q)
        center=bcal['model'].predict(x.iloc[te])
        for name,expected in [('interval_center',center),('interval_lower',center-q),('interval_upper',center+q)]:
            c.equal('calibrator%d/'%f+name,z[name][te],expected)
        for pos,i in enumerate(cal):
            for j,t in enumerate(targets):cal_expected.append(dict(outer_fold=f,beer=int(beer[i]),target=t,prediction=cp[pos,j],observed=y[i,j],abs_residual=residual[pos,j],cal_position=pos))
        for j,t in enumerate(targets):quant_expected.append(dict(outer_fold=f,target=t,n_cal=40,order_k=k,q=q[j],alpha=.1))
        diagnosis,median,rscale=ood(x.iloc[tr],x.iloc[te])
        for pos,i in enumerate(te):ood_expected.append(dict(beer=int(beer[i]),outer_fold=f,**{key:v[pos] for key,v in diagnosis.items()}))
        c.equal('outer%d/OOD_train_median'%f,b['ood'].median,median)
        c.equal('outer%d/OOD_train_robust_scale'%f,b['ood'].robust_scale,rscale)
    c.equal('all_outer_training_Y_SD',z['train_sd'],np.asarray(scales))
    contexts.append(('deployment',0,np.arange(250),SEED+100));roles('deployment',0,'full_train',np.arange(250))
    for context,f,ix,seed in contexts:
        for inner,(tr,va) in enumerate(KFold(3,shuffle=True,random_state=seed).split(ix),1):
            roles(context,f,'inner_train',ix[tr],inner);roles(context,f,'inner_validation',ix[va],inner)
    for f,(tr,te) in enumerate(GroupKFold(5).split(x,y,chem.tasting_category_fine),1):
        roles('style_extrapolation',f,'train',tr);roles('style_extrapolation',f,'test',te)
        c.check('style%d/no_style_overlap'%f,set(chem.tasting_category_fine.iloc[tr]).isdisjoint(chem.tasting_category_fine.iloc[te]))
    c.table('all_outer_inner_proper_cal_deployment_style_roles',pd.read_csv(base/'role_membership.csv'),pd.DataFrame(expected_roles),['context','outer_fold','inner_fold','role','position'],['row_index','beer'])
    tuning=pd.read_csv(base/'tuning.csv');selected=pd.read_csv(base/'selection.csv');selection_expected=[]
    for context,f,ix,seed in contexts:
        records=[]
        for candidate in spec['candidates']:
            leafrows=[]
            for leaf in candidate.get('leaf_grid',[0]):
                subset=tuning[(tuning.context==context)&(tuning.outer_fold==f)&(tuning.candidate==candidate['id'])&(tuning.leaf==leaf)]
                c.check('inner_complete/%s/%s/%s/%s'%(context,f,candidate['id'],leaf),len(subset)==3 and set(subset.inner_fold)=={1,2,3} and (subset.inner_seed==seed).all() and np.isfinite(subset.score).all())
                leafrows.append(dict(candidate=candidate['id'],leaf=leaf,score=float(subset.score.mean())))
            best=max(r['score'] for r in leafrows)
            records.append(min([r for r in leafrows if best-r['score']<=1e-12],key=lambda r:(r['leaf']!=8,-r['leaf'])))
        best=max(r['score'] for r in records)
        winner=min([r for r in records if best-r['score']<=1e-12],key=lambda r:spec['tie_order'].index(r['candidate']))
        for r in records:selection_expected.append(dict(context=context,outer_fold=f,selected=r['candidate']==winner['candidate'],**r))
    c.check('inner_tuning_exact_row_count',len(tuning)==sum(len(row.get('leaf_grid',[0])) for row in spec['candidates'])*3*len(contexts))
    c.table('inner_selection_recomputed',selected,pd.DataFrame(selection_expected),['context','outer_fold','candidate'],['leaf','score','selected'])
    for name,p in pp.items():
        c.equal('OOF_CSV/'+name,pd.read_csv(base/('oof_%s.csv'%name)).set_index('beer').loc[beer,targets],p)
        if name.startswith('Legacy'):
            legacy=pd.read_csv(OUT.parent/('q1/oof_%s.csv'%name.replace('Legacy',''))).set_index('beer').loc[beer,targets]
            c.equal('legacy_unchanged_OOF/'+name,p,legacy)
        for f in range(1,6):
            te=fold==f;sd=scales[f-1]
            folds.append(dict(model=name,outer_fold=f,**metrics(y[te],p[te],sd)))
            for j,t in enumerate(targets):target_folds.append(dict(model=name,outer_fold=f,target=t,train_sd=sd[j],rmse=float(np.sqrt(np.mean((y[te,j]-p[te,j])**2))),nrmse=float(np.sqrt(np.mean((y[te,j]-p[te,j])**2))/sd[j])))
            for group,js in groups.items():group_folds.append(dict(model=name,outer_fold=f,group=group,**metrics(y[te][:,js],p[te][:,js],sd[js])))
    folds=pd.DataFrame(folds);summary=[]
    for name,p in pp.items():
        m=metrics(y,p,y.std(0));m['legacy_pooled_macro_nrmse']=m.pop('macro_nrmse')
        summary.append(dict(model=name,primary_fold_macro_nrmse=float(folds[folds.model==name].macro_nrmse.mean()),**m))
    c.table('all_pooled_primary_metrics',pd.read_csv(base/'metrics.csv'),pd.DataFrame(summary),['model'],list(summary[0].keys())[1:])
    c.table('all_fold_metrics',pd.read_csv(base/'fold_metrics.csv'),folds,['model','outer_fold'],['rmse','mae','macro_r2','macro_spearman','macro_nrmse'])
    c.table('all_target_fold_metrics',pd.read_csv(base/'per_target_fold_metrics.csv'),pd.DataFrame(target_folds),['model','outer_fold','target'],['train_sd','rmse','nrmse'])
    c.table('all_group_fold_metrics',pd.read_csv(base/'group_fold_metrics.csv'),pd.DataFrame(group_folds),['model','outer_fold','group'],['macro_nrmse','rmse','mae','macro_r2'])
    c.table('all_calibration_residuals',pd.read_csv(base/'calibration_residuals.csv'),pd.DataFrame(cal_expected),['outer_fold','beer','target'],['prediction','observed','abs_residual','cal_position'])
    c.table('all_calibration_order_statistics',pd.read_csv(base/'calibration_quantiles.csv'),pd.DataFrame(quant_expected),['outer_fold','target'],['q','order_k','n_cal','alpha'])
    c.table('marginal_coverage_width',pd.read_csv(base/'interval_per_target.csv'),pd.DataFrame(dict(target=targets,coverage=coverage.mean(0),mean_width=width.mean(0))),['target'],['coverage','mean_width'])
    c.table('OOF_OOD_diagnostics',pd.read_csv(base/'ood_diagnostics.csv'),pd.DataFrame(ood_expected),['beer','outer_fold'],list(ood_expected[0].keys())[2:])
    missing=np.load(base/'missingness.npz',allow_pickle=False);mask_ok=pred_ok=True;missing_expected=[];spec_expected=[]
    for f in range(1,6):
        tr,te=np.flatnonzero(fold!=f),np.flatnonzero(fold==f)
        threshold=float(x.iloc[tr]['ethanol..v.v.'].median());fraction=float((x.iloc[tr]['ethanol..v.v.']>threshold).mean())
        for mi,mech in enumerate(['MCAR','MAR']):
            for ri,rate in enumerate([.05,.1,.2]):
                for seed in [20261024,20261025,20261026]:
                    derived=seed+100*f+10000*(mi*3+ri);a=x.iloc[te].to_numpy(float).copy();observed=np.isfinite(a)
                    low=rate if mi==0 else rate/(1+2*fraction);high=low if mi==0 else 3*low
                    prob=np.full((50,1),rate) if mi==0 else np.where(x.iloc[te]['ethanol..v.v.'].to_numpy()>threshold,high,low)[:,None]
                    mask=(np.random.RandomState(derived).uniform(size=a.shape)<prob)&observed
                    if mi==1:mask[:,features.index('ethanol..v.v.')]=False
                    k=len(spec_expected);spec_expected.append((f,mi,ri,seed,derived));mask_ok &= np.array_equal(mask,missing['masks'][k]);a[mask]=np.nan
                    pred=models[f].predict(pd.DataFrame(a,columns=features,index=x.index[te]));pred_ok &= np.allclose(pred,missing['predictions'][k],rtol=1e-9,atol=1e-11)
                    missing_expected.append(dict(outer_fold=f,mechanism=mech,rate=rate,base_seed=seed,derived_seed=derived,masked_cells=int(mask.sum()),**metrics(y[te],pred,scales[f-1])))
    c.equal('all90_missingness_specs',missing['specs'],np.asarray(spec_expected))
    c.check('all90_exact_test_only_masks_MCAR_MAR',mask_ok)
    c.check('all90_masked_predictions_model_replay',pred_ok)
    c.table('all90_missingness_metrics',pd.read_csv(base/'missingness_fold.csv'),pd.DataFrame(missing_expected),['outer_fold','mechanism','rate','base_seed'],['derived_seed','masked_cells','macro_nrmse','rmse','mae'])
    full=joblib.load(base/'point_model.joblib');trained_state(c,full,x,y,np.arange(250),beer,'deployment')
    c.equal('deployment_saved_prediction_replay',pd.read_csv(base/'predictions_fitted_processed.csv')[targets],full['model'].predict(x))
    c.check('raw0_6_all_NA_not_fabricated',pd.read_csv(base/'original_raw_0_6_UNIDENTIFIABLE.csv')[targets].isna().all().all())
    from q1_interface_v2 import predict_profiles,predict_intervals
    test=x.iloc[:3].copy();test.index=['audit_a','audit_b','audit_c'];api=predict_intervals(test)
    expected=joblib.load(base/'calibrator_1.joblib')
    c.equal('API_interval_own_proper_center',api['center'],expected['model'].predict(test))
    c.equal('API_interval_own_q',api['upper']-api['center'],np.tile(expected['q'],(3,1)))
    c.check('API_index_and_default_calibrator1',api['center'].index.equals(test.index) and api['metadata']['calibrator_id']==1)
    for name,frame in [('missing_column',test.drop(columns=[features[0]])),('infinite',test.assign(**{features[0]:np.inf}))]:
        rejected=False
        try:predict_profiles(frame)
        except (ValueError,TypeError):rejected=True
        c.check('API_rejects_'+name,rejected)
    c.numbers.update(primary_selector_nrmse=float(pd.DataFrame(summary).set_index('model').loc['NestedSelector','primary_fold_macro_nrmse']),marginal_coverage=float(coverage.mean()),mean_interval_width=float(width.mean()),n_ood=int(pd.DataFrame(ood_expected).ood_flag.sum()),calibration_order_k=37,independent_scope='All saved predictions, training-state statistics, roles, tuning arithmetic, 90 masks and APIs; not a second full 330-fit model-selection experiment.')
