#!/usr/bin/env python3
"""Independent numerical checks: never imports v3 training modules."""
import hashlib
import json
import math
from pathlib import Path
import numpy as np
import pandas as pd
from scipy import linalg,stats
from scipy.spatial.distance import cdist
from threadpoolctl import threadpool_limits
from retrain_verify import verify_q1 as verify_continuous_q1, _rank_residual
from unified_common import build_outer_roles,build_generation_roles


def read_csv(path):
    # Producers write 17 significant digits. Round-trip parsing is essential for
    # exact threshold ties; pandas' default fast parser can shift the last bit.
    return pd.read_csv(path,float_precision='round_trip')


def require(ok,message):
    if not bool(ok):raise ValueError('Independent unified verification: '+message)


def close(a,b,p,message):
    np.testing.assert_allclose(np.asarray(a,float),np.asarray(b,float),
       rtol=p['reproducibility']['numeric_rtol'],atol=p['reproducibility']['numeric_atol'],err_msg=message,equal_nan=False)


def bh(p):
    shape=np.asarray(p).shape;flat=np.asarray(p).ravel();order=np.argsort(flat,kind='stable')
    v=np.minimum.accumulate((flat[order]*len(flat)/np.arange(1,len(flat)+1))[::-1])[::-1]
    result=np.empty_like(flat);result[order]=np.minimum(v,1.)
    return result.reshape(shape)


def _stored_transform(x,audit):
    return np.arcsinh((np.asarray(x,float)-np.asarray(audit['median']))/np.asarray(audit['scale']))


def verify_q1(root,data,p):
    root=Path(root)
    result=verify_continuous_q1(root,data,p)
    guard_records=json.loads((root/'ood_fit_parameters.json').read_text())
    ood=read_csv(root/'ood.csv').set_index('beer')
    require(len(ood)==len(data['beer']) and ood.index.is_unique,'Q1 complete OOD identities')
    intervals=read_csv(root/'intervals.csv.gz')
    grades=read_csv(root/'constructed_grades.csv.gz')
    require(len(grades)==len(data['beer'])*len(data['targets'])*2,'Q1 complete two grade constructions')
    require(not grades.duplicated(['beer','target','construction']).any(),'Q1 unique grade keys')
    roles=build_outer_roles(data,p)
    for role in roles:
        f=role['fold'];proper,test=role['proper'],role['test']
        guard=next(a for a in guard_records if a['fold']==f)
        require(guard['fit_rows']==proper.tolist(),'Q1 OOD guard fit rows are proper')
        # Audit parameters must be bound to the actual proper role, not to cal/test.
        a=np.asarray(data['x'].iloc[proper],float)
        med=[];scale=[]
        for column in a.T:
            v=column[np.isfinite(column)]
            if len(v):
                iq=np.quantile(v,.75)-np.quantile(v,.25);sd=np.std(v)
                med.append(np.median(v));scale.append(iq if iq>1e-12 else sd if sd>1e-12 else 1.)
            else:med.append(0.);scale.append(1.)
        close(guard['transform']['median'],med,p,'Q1 proper median')
        close(guard['transform']['scale'],scale,p,'Q1 proper scale')
        z=_stored_transform(a,guard['transform']);z=np.where(np.isfinite(z),z,0.)
        zmean=z.mean(axis=0);zsd=np.where(z.std(axis=0)>1e-12,z.std(axis=0),1.)
        threshold=np.quantile(np.max(np.abs((z-zmean)/zsd),axis=1),p['q1']['ood']['training_quantile'])
        testz=_stored_transform(data['x'].iloc[test],guard['transform']);testz=np.where(np.isfinite(testz),testz,0.)
        scores=np.max(np.abs((testz-zmean)/zsd),axis=1)
        saved=ood.loc[data['beer'][test]]
        close(saved.score,scores,p,'Q1 OOD scores')
        close(saved.threshold,threshold,p,'Q1 OOD training threshold')
        require(np.array_equal(saved.accepted,scores<=threshold),'Q1 OOD acceptance')
        for j,target in enumerate(data['targets']):
            ii=intervals[(intervals['fold']==f)&(intervals.target==target)].set_index('beer').loc[data['beer'][test]]
            yy=data['y'][proper,j];ordered=np.sort(yy);knots=np.quantile(yy,[.05,.5,.95]);unique=np.unique(knots)
            levels=np.array([np.mean(np.array([0.,3.,6.])[knots==k]) for k in unique])
            for method in ('ecdf_midrank','quantile_hypothesis'):
                gg=grades[(grades['fold']==f)&(grades.target==target)&(grades.construction==method)].set_index('beer').loc[data['beer'][test]]
                for part in ('lower','center','upper'):
                    value=ii[part].to_numpy()
                    expected=3.*(np.searchsorted(ordered,value,'left')+np.searchsorted(ordered,value,'right'))/len(ordered) if method=='ecdf_midrank' else np.interp(value,unique,levels,left=0.,right=6.)
                    close(gg[part],expected,p,'Q1 proper-only constructed '+part)
                    close(gg[part+'_grade'],np.floor(np.clip(expected,0,6)+.5),p,'Q1 constructed integer grade')
                require(np.array_equal(gg.accepted,saved.accepted),'Q1 grade delivery guard')
                require(gg.loc[~gg.accepted,'delivery_grade'].isna().all(),'Q1 rejected grade withheld')
                close(gg.loc[gg.accepted,'delivery_grade'],gg.loc[gg.accepted,'center_grade'],p,'Q1 accepted hypothesis delivery')
    result.update(ood_and_grade_parameters_independently_bound_to_proper=True,
                  ood_acceptance_rate=float(ood.accepted.mean()),constructed_cells=len(grades))
    return result


def verify_q2(root,data,p):
    root=Path(root);cfg=p['q2'];B=cfg['null']['permutations']
    x=data['x'].loc[:,data['molecules']].to_numpy(float);y=data['y'];styles=np.asarray(data['styles'])
    # Canonical C layout fixes the float64 norm summation order. Mathematical
    # equality alone does not promise an unrounded byte-stream digest.
    xr=np.array(_rank_residual(x,styles),dtype=float,order='C')
    yr=np.array(_rank_residual(y,styles),dtype=float,order='C')
    xt=np.asfortranarray(xr.T)
    denominator=np.sqrt(np.sum(xr*xr,axis=0))[:,None]*np.sqrt(np.sum(yr*yr,axis=0))[None,:]
    def statistic(v):
        cross=linalg.blas.dgemm(1.,xt,np.asfortranarray(v))
        ratio=np.divide(cross,denominator,out=np.zeros_like(cross),where=denominator>1e-12)
        return np.abs(np.clip(ratio,-1.,1.))
    observed=statistic(yr);counts=np.zeros(observed.shape,np.int64)
    audit=np.load(root/'null_audit.npz',allow_pickle=False)
    evidence=np.load(root/'permutation_evidence.npz',allow_pickle=False)
    require(list(evidence['molecules'])==data['molecules'] and list(evidence['targets'])==data['targets'],'Q2 scientific identities')
    close(evidence['observed_absolute'],observed,p,'Q2 original observed statistic')
    rng=np.random.default_rng(cfg['null']['seed']);blocks=[np.flatnonzero(styles==s) for s in np.unique(styles)]
    digest=hashlib.sha256()
    with threadpool_limits(limits=1):
        for iteration in range(B):
            perm=np.arange(len(y))
            for block in blocks:perm[block]=rng.permutation(block)
            absolute=statistic(yr[perm])
            counts+=absolute>=observed-cfg['null']['comparison_atol']
            digest.update(np.asarray(absolute,dtype='<f8',order='C').tobytes())
            if iteration<len(audit['source_row_indices']):
                require(np.array_equal(perm,audit['source_row_indices'][iteration]),'Q2 retained joint permutation IDs')
                close(absolute,audit['absolute_correlation'][iteration],p,'Q2 retained null matrix')
    metadata=json.loads((root/'permutation_metadata.json').read_text())
    require(digest.hexdigest()==metadata['stream_sha256'],'Q2 entire null-statistic stream digest')
    require(np.array_equal(evidence['counts'],counts),'Q2 full-budget exceedance counts')
    pv=(counts+1.)/(B+1.);q=bh(pv)
    close(evidence['p'],pv,p,'Q2 plus-one p');close(evidence['q'],q,p,'Q2 global BH')
    pairs=read_csv(root/'all_pairs.csv');top=read_csv(root/'top3.csv')
    keys=['target','feature'];authority=pairs[pairs.consensus_rank<=3].set_index(keys).sort_index()
    actual=top.set_index(keys).sort_index()
    pd.testing.assert_frame_equal(authority,actual,check_exact=False,rtol=1e-9,atol=1e-10)
    require(len(pairs)==observed.size and not pairs.duplicated(keys).any(),'Q2 all pair family keys')
    mi={v:i for i,v in enumerate(data['molecules'])};ti={v:i for i,v in enumerate(data['targets'])}
    close(pairs.permutation_p,[pv[mi[a],ti[b]] for a,b in zip(pairs.feature,pairs.target)],p,'Q2 table p')
    close(pairs.bh_q,[q[mi[a],ti[b]] for a,b in zip(pairs.feature,pairs.target)],p,'Q2 table q')
    bootstrap=read_csv(root/'bootstrap_selections.csv.gz')
    for scheme in ('style_stratified','ordinary_pairs'):
        for method in ('correlation','ridge','consensus'):
            subset=bootstrap[(bootstrap.scheme==scheme)&(bootstrap.method==method)]
            freq=subset.groupby(keys).size().reindex(pd.MultiIndex.from_frame(pairs[keys]),fill_value=0).to_numpy()/cfg['bootstrap'][scheme]
            close(pairs[scheme+'_'+method+'_frequency'],freq,p,'Q2 bootstrap frequency')
    oof=read_csv(root/'oof_predictions.csv.gz')
    expected_models={'StyleMean','SelectedTop3','Top3GroupUnion','Full217','Full217MinusGroups'}
    require(set(oof.model)==expected_models and len(oof)==len(y)*len(data['targets'])*len(expected_models),'Q2 complete OOF model family')
    require(not oof.duplicated(['model','beer','target']).any(),'Q2 unique OOF')
    bi={int(v):i for i,v in enumerate(data['beer'])};rows=np.array([bi[int(b)] for b in oof.beer]);cols=np.array([ti[t] for t in oof.target])
    close(oof.observed_processed_y,y[rows,cols],p,'Q2 OOF official truth')
    close(oof.error,oof.predicted_processed_y-oof.observed_processed_y,p,'Q2 OOF errors')
    roles=build_outer_roles(data,p);row_fold=np.zeros(len(y),int)
    sds={}
    for r in roles:row_fold[r['test']]=r['fold'];sds[r['fold']]=np.maximum(y[r['train']].std(axis=0),1e-12)
    require(np.array_equal(oof['fold'],row_fold[rows]),'Q2 OOF outer-role membership')
    close(oof.train_population_sd,[sds[f][j] for f,j in zip(oof['fold'],cols)],p,'Q2 training-only normalization')
    target=oof.groupby(['fold','model','target']).agg(mse=('error',lambda v:np.mean(v*v)),sd=('train_population_sd','first'))
    nrmse=np.sqrt(target.mse)/target.sd
    metric=read_csv(root/'fold_target_errors.csv').set_index(['fold','model','target']).sort_index()
    close(metric.nrmse,nrmse.sort_index(),p,'Q2 fold target normalized errors')
    # Priority is tied to independently recomputed OOF target gains, not copied flags.
    means=nrmse.groupby(['model','target']).mean()
    better={t:means.loc[('SelectedTop3',t)]<means.loc[('StyleMean',t)] for t in data['targets']}
    expected=(top.style_stratified_consensus_frequency>=cfg['priority_screen']['stratified_frequency_min'])&(top.bh_q<=cfg['priority_screen']['fdr_max'])&top.target.map(better)
    require(np.array_equal(top.priority_screen,expected),'Q2 exploratory screen')
    return {'passed':True,'full_null_statistics_recomputed':int(B*observed.size),'null_stream_sha256':digest.hexdigest(),
            'bh_discoveries':int((q<=.05).sum()),'priority_top3_count':int(expected.sum()),
            'per_model_macro_nrmse':{str(k):float(v) for k,v in nrmse.groupby('model').mean().items()}}


def verify_q3(root,data,p):
    root=Path(root)
    samples=np.load(root/'samples_native.npz',allow_pickle=False)
    native=samples['x'];index=read_csv(root/'sample_index.csv')
    require(len(native)==len(index) and np.array_equal(index.sample_row,np.arange(len(index))),'Q3 sample IDs')
    require(list(samples['features'])==data['features'],'Q3 source order')
    raw_lookup={int(b):i for i,b in enumerate(data['beer'])}
    measured=index[index.source_beer.notna() & index.kind.isin(['c_real_positive','b_real_reference','acal_real_positive'])]
    for row in measured.itertuples():
        require(np.array_equal(native[int(row.sample_row)],data['x'].iloc[raw_lookup[int(row.source_beer)]].to_numpy(float),equal_nan=True),'Q3 measured sample bound to original beer')
    audit=json.loads((root/'audit.json').read_text())
    roles=build_generation_roles(data,p);saved_roles=read_csv(root/'roles.csv')
    for role in roles:
        for name in ('afit','acal','b','c'):
            part=saved_roles[(saved_roles['split']==role['split'])&(saved_roles.role==name)]
            require(set(part.beer)==set(data['beer'][role[name]]),'Q3 role identities '+name)
    tests=read_csv(root/'gate_test_scores.csv');cal=read_csv(root/'gate_calibration_cases.csv')
    geometry_checked=0
    for sa in audit['splits']:
        split=sa['split'];ga=sa['gate'];scale=ga['scale']
        if scale is None:continue
        role=roles[split]
        require(ga['fit_rows']==len(role['afit']) and ga['calibration_rows']==len(role['acal']),'Q3 gate role sizes')
        # Afit transform must reproduce reference rows, never a C-fitted scale.
        transform=scale['common_transform']
        med,sc=[],[]
        for column in data['x'].iloc[role['afit']].to_numpy(float).T:
            v=column[np.isfinite(column)]
            if len(v):
                iq=np.quantile(v,.75)-np.quantile(v,.25);sd=np.std(v)
                med.append(np.median(v));sc.append(iq if iq>1e-12 else sd if sd>1e-12 else 1.)
            else:med.append(0.);sc.append(1.)
        close(transform['median'],med,p,'Q3 Afit-only median')
        close(transform['scale'],sc,p,'Q3 Afit-only robust scale')
        afit=_stored_transform(data['x'].iloc[role['afit']],transform)
        afit=np.where(np.isfinite(afit),afit,np.asarray(scale['transformed_imputation']))
        for style,model in ga['styles'].items():
            sub=tests[(tests['split']==split)&(tests['style']==style)]
            if not model['calibrated']:
                require((sub.decision=='unknown').all(),'Q3 unsupported does not pass')
                continue
            reference=np.asarray(model['reference']);mean=np.asarray(model['mean']);basis=np.asarray(model['basis'])
            expected=afit[np.asarray(data['styles'])[role['afit']]==style]
            complete=np.isfinite(data['x'].iloc[role['afit']].to_numpy()[np.asarray(data['styles'])[role['afit']]==style]).all(axis=1)
            close(reference,expected[complete],p,'Q3 references are actual complete Afit rows')
            for frame in (sub,cal[(cal['split']==split)&(cal['style']==style)]):
                values=native[frame.sample_row.astype(int)]
                z=_stored_transform(values,transform);z=np.where(np.isfinite(z),z,np.asarray(scale['transformed_imputation']))
                centered=z-mean
                projection=np.einsum('ij,jk->ik',np.einsum('ij,kj->ik',centered,basis,optimize=False),basis,optimize=False)
                residual=np.sqrt(np.mean((centered-projection)**2,axis=1))
                nearest=cdist(z,reference).min(axis=1)/np.sqrt(z.shape[1])
                extrapolation=np.max(np.abs(centered)/np.asarray(model['coordinate_sd']),axis=1)
                raw=np.column_stack([residual,nearest,extrapolation])
                if 'label' in frame:
                    positive=(frame['label']=='positive').to_numpy()&np.isfinite(values).all(axis=1)
                    pr=raw[positive]
                    close(model['score_center'],np.median(pr,axis=0),p,'Q3 normalization uses Acal positives only')
                    close(model['score_scale'],np.maximum(np.quantile(pr,.75,axis=0)-np.quantile(pr,.25,axis=0),1e-8),p,'Q3 Acal score spread')
                geom=np.max((raw-np.asarray(model['score_center']))/np.asarray(model['score_scale']),axis=1)
                copies=cdist(z,reference,metric='chebyshev').min(axis=1)<=p['q3']['copy_epsilon']
                finite=np.isfinite(values).all(axis=1)
                close(frame.loc[finite,'geometry'],geom[finite],p,'Q3 replayed geometry')
                # Once independently checked to protocol tolerance, exact gate
                # decisions bind to the producer's round-tripped float64 score,
                # not to last-bit differences of another contraction layout.
                saved_geometry=frame['geometry'].to_numpy(float)
                decision=np.where(~finite,'unknown',np.where((saved_geometry<=model['threshold'])&~copies,'accept','reject'))
                require(np.array_equal(frame.decision,decision),'Q3 joint geometric/anti-copy/unknown decision')
                geometry_checked+=int(finite.sum())
            # Recompute calibration grid joint decisions and first-tie selection.
            cases=cal[(cal['split']==split)&(cal['style']==style)]
            for grid in model['threshold_grid']:
                positive=cases[(cases.label=='positive')&cases.finite]
                negative=cases[(cases.label!='positive')&cases.finite]
                pa=(positive.geometry<=grid['threshold'])&~positive.exact_copy.astype(bool)
                na=(negative.geometry<=grid['threshold'])&~negative.exact_copy.astype(bool)
                close(grid['balanced_accuracy'],.5*(pa.mean()+1.-na.mean()),p,'Q3 calibrated joint balanced accuracy')
            best=max(model['threshold_grid'],key=lambda r:r['balanced_accuracy'])
            close(model['threshold'],best['threshold'],p,'Q3 first-best threshold')
    metrics=read_csv(root/'distribution_metrics.csv');ed_count=0
    for row in metrics.itertuples():
        if not np.isfinite(row.energy_distance):continue
        part=index[(index['split']==row.split)&(index['style']==row.style)]
        a=native[part[(part.kind==row.kind)&(part.config==row.config)].sample_row.astype(int)]
        c=native[part[part.kind=='c_real_positive'].sample_row.astype(int)]
        scale=audit['splits'][int(row.split)]['gate']['scale']
        az=_stored_transform(a,scale['common_transform']);cz=_stored_transform(c,scale['common_transform'])
        require(len(a)==len(c) and len(a)>0,'Q3 ED matched sample counts')
        ed=2*cdist(az,cz).mean()-cdist(az,az).mean()-cdist(cz,cz).mean()
        close(row.energy_distance,ed,p,'Q3 independent energy distance')
        ed_count+=1
    return {'passed':True,'sample_rows':len(index),'geometric_cases_replayed':geometry_checked,
            'matched_energy_distances_recomputed':ed_count,'gate_not_authenticity_certificate':True}


def verify_migration(root,data,p):
    root=Path(root);choices=read_csv(root/'choices.csv');checks=read_csv(root/'candidate_checks.csv.gz')
    profile=np.load(root/'chosen_profiles.npz',allow_pickle=False)['native'];ids=read_csv(root/'profile_index.csv')
    require(len(profile)==len(choices)==len(ids),'Migration choices/profiles cardinality')
    lookup={int(v):i for i,v in enumerate(data['beer'])};x=data['x'].to_numpy(float)
    roles=build_generation_roles(data,p);ci=[data['features'].index(v) for v in p['migration']['protected_chemical_fields']]
    calibration=read_csv(root/'calibration.csv.gz');q_by_split={}
    ti={t:j for j,t in enumerate(data['targets'])}
    for split in range(p['migration']['splits']):
        frame=calibration[calibration['split']==split]
        require(not frame.duplicated(['beer','target']).any(),'Migration unique calibration keys')
        require(set(frame.beer)==set(data['beer'][roles[split]['acal']]),'Migration cal roles')
        q_by_split[split]={}
        for name,j in ti.items():
            part=frame[frame.target==name]
            require(set(part.beer)==set(data['beer'][roles[split]['acal']]),'Migration complete per-target calibration')
            close(part.observed,[data['y'][lookup[int(b)],j] for b in part.beer],p,'Migration real calibration labels')
            k=math.ceil((len(part)+1)*(1-p['q1']['interval']['alpha']))
            value=np.sort(np.abs(part.observed-part.predicted))[k-1]
            close(part.q,value,p,'Migration calibration quantile')
            q_by_split[split][name]=value
    for check in checks.itertuples():
        delta=np.fromstring(check.proxy_delta,sep=';');margin=np.fromstring(check.risk_margin,sep=';')
        expected=np.array([2*q_by_split[int(check.split)][t] for t in p['migration']['protected_sensory']])
        close(margin,expected,p,'Migration declared twice-marginal uncertainty margin')
        close(np.fromstring(check.risk_upper,sep=';'),delta+margin,p,'Migration proxy-risk upper heuristic')
        close(check.max_risk_upper,np.max(delta+margin),p,'Migration max risk')
    for i,row in enumerate(choices.itertuples()):
        source=x[lookup[int(row.source_beer)]]
        if row.context=='holdout_C':require(lookup[int(row.source_beer)] in roles[int(row.split)]['c'],'Migration primary is C source')
        if row.fallback:
            require(np.array_equal(source,profile[i],equal_nan=True),'Migration exact-source/missingness fallback')
            require(not row.feasible_nonzero,'Migration fallback not success')
        else:
            require(np.isfinite(source[ci]).all() and np.isfinite(profile[i]).all(),'Migration unknown endpoints cannot pass')
            require(np.all(profile[i,ci]<=source[ci]+1e-10),'Migration chemical endpoints nonincrease')
            require(row.gate=='accept' and not row.ood and row.feasible_nonzero,'Migration gate/risk conjunction')
            require(row.max_risk_upper<=1e-10,'Migration surrogate margin')
        group=checks[(checks['split']==row.split)&(checks.context==row.context)&(checks.source_beer==row.source_beer)]
        require(len(group)==len(p['migration']['alpha_grid']),'Migration frozen candidate budget')
        require(np.array_equal(np.sort(group.alpha),np.sort(p['migration']['alpha_grid'])),'Migration candidate alpha grid')
        require(not group.real_sensory_verified.any(),'Migration no fictitious blind verification')
    return {'passed':True,'choice_cases':len(choices),'exact_fallbacks':int(choices.fallback.sum()),
            'nonzero_cases':int((~choices.fallback).sum()),'sensory_causal_verification':False}


def verify_outputs(root,data,p):
    root=Path(root)
    return {'q1':verify_q1(root/'q1',data,p),'q2':verify_q2(root/'q2',data,p),
            'q3':verify_q3(root/'q3',data,p),'migration':verify_migration(root/'migration',data,p)}
