#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Independent arithmetic checks for Q2 v2, without importing its producer.

Writes only output/research_v2/q2/validation.json. Replays six bootstrap fits,
all saved selection counts and reference/matched group counts; reconstructs
all nonlinear perturbations and all five forest fits using saved source rows.
"""
import os
for _name in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS',
              'VECLIB_MAXIMUM_THREADS','NUMEXPR_NUM_THREADS','BLIS_NUM_THREADS'):
    os.environ[_name]='1'
import hashlib
import json
import time
from pathlib import Path
import numpy as np
import pandas as pd
from scipy import linalg, stats
from scipy.cluster.hierarchy import linkage, fcluster
from scipy.spatial.distance import squareform
from sklearn.ensemble import ExtraTreesRegressor
from sklearn.metrics import r2_score
from threadpoolctl import threadpool_limits

ROOT=Path(__file__).resolve().parents[3]
TRACK=ROOT/'赛道A-啤酒'
OUT=TRACK/'output'/'research_v2'/'q2'
CODE=TRACK/'code'/'research_v2'
DATA=ROOT/'题目'/'初赛赛题'/'赛道A'/'附件'
HASH='640a7fc1358b7b29383eef662b9b4d7bc993708601ef186be262856a5aa7a524'
METHODS=['style_rank_correlation','style_rank_ridge','consensus']
SCHEMES=['style_stratified','ordinary_pairs']
THRESHOLDS=[.6,.7,.8]


def digest(p): return hashlib.sha256(Path(p).read_bytes()).hexdigest()

def close(a,b):
    np.testing.assert_allclose(a,b,rtol=1e-9,atol=1e-11,equal_nan=True)

def independent_rank(a):
    a=np.asarray(a,float)
    a=np.where(np.isnan(a),np.nanmedian(a,axis=0),a)
    r=stats.rankdata(a,axis=0,method='average')
    sd=r.std(axis=0,ddof=0)
    return (r-r.mean(axis=0))/np.where(sd>1e-12,sd,1)

def descending(a):
    order=np.argsort(-a,axis=0,kind='stable')
    ranks=np.empty_like(order)
    np.put_along_axis(ranks,order,np.broadcast_to(np.arange(len(a))[:,None]+1,a.shape),axis=0)
    return ranks

def independent_fit(X,Y,s):
    x,y=independent_rank(X),independent_rank(Y)
    # Explicit dummy-variable projection, unlike producer's per-style loops.
    S=pd.get_dummies(s,dtype=float).to_numpy()
    xr=x-np.einsum('ik,kj->ij',S,linalg.lstsq(S,x)[0],optimize=False)
    yr=y-np.einsum('ik,kj->ij',S,linalg.lstsq(S,y)[0],optimize=False)
    rhs=np.einsum('ki,kj->ij',xr,yr,optimize=False)
    gram=np.einsum('ki,kj->ij',xr,xr,optimize=False)
    beta=linalg.solve(gram+25*np.eye(len(gram)),rhs,assume_a='pos')
    denominator=np.sqrt(np.sum(xr*xr,axis=0)[:,None]*np.sum(yr*yr,axis=0)[None,:])
    corr=np.divide(rhs,denominator,out=np.zeros_like(rhs),where=denominator>1e-12)
    rr=descending(np.abs(corr)); rb=descending(np.abs(beta))
    meanrank=(rr+rb)/2
    tops=np.asarray([np.argsort(-np.abs(corr),axis=0,kind='stable')[:3],
                     np.argsort(-np.abs(beta),axis=0,kind='stable')[:3],
                     np.argsort(meanrank,axis=0,kind='stable')[:3]])
    C=np.clip(np.einsum('ki,kj->ij',x,x,optimize=False)/len(x),-1,1);np.fill_diagonal(C,1)
    marginal=np.einsum('ki,kj->ij',x,y,optimize=False)/len(x)
    # Scalar einsum keeps this independent of producer BLAS and avoids the
    # NumPy 2/Accelerate spurious FP-status matmul warning documented in v1.
    normal=np.einsum('ij,jk->ik',gram+25*np.eye(len(gram)),beta,optimize=False)-rhs
    assert np.isfinite(normal).all() and np.max(np.abs(normal))<1e-9
    return corr,beta,meanrank,tops,C,marginal,float(np.max(np.abs(normal)))

def independent_groups(C,h):
    D=np.clip(1-np.abs(C),0,1);np.fill_diagonal(D,0)
    labels=fcluster(linkage(squareform(D,checks=False),method='complete'),t=1-h,criterion='distance')
    groups=[np.flatnonzero(labels==i) for i in np.unique(labels)]
    groups.sort(key=lambda a:int(a[0]))
    out=np.empty(len(C),dtype=int)
    for g,ix in enumerate(groups):
        out[ix]=g
        if len(ix)>1: assert np.min(np.abs(C[np.ix_(ix,ix)]))>=h-1e-10
    return out,groups

def group_name(h,g): return 'G%02d_%03d'%(round(h*100),g+1)


def validate():
    started=time.time();checks=[]
    manifest=json.loads((OUT/'run_manifest.json').read_text())
    assert digest(CODE/'protocol.json')==manifest['protocol_sha256']==HASH
    assert not manifest['official_GBM_SHAP_used'] and not manifest['causal_claim'] and not manifest['external_validation']
    for name,h in manifest['source_sha256'].items(): assert digest(CODE/name)==h,(name,'source hash')
    for name,h in manifest['input_sha256'].items(): assert digest(ROOT/name)==h,(name,'input hash')
    for name,h in manifest['artifact_sha256'].items(): assert digest(OUT/name)==h,(name,'artifact hash')
    checks.append('protocol_sources_inputs_and_scientific_artifact_hashes')
    baseline=json.loads((TRACK/'output'/'research_v2'/'baseline_manifest.json').read_text())
    for path,h in baseline['files'].items(): assert digest(ROOT/path)==h,(path,'frozen preservation')
    preservation=json.loads((OUT/'preservation_checks.json').read_text())
    assert preservation['status']=='PASS' and preservation['protected_file_count']==len(baseline['files'])
    checks.append('all_frozen_legacy_paper_and_official_attachment_fingerprints_preserved')
    raw=pd.read_csv(DATA/'1.csv');yr=pd.read_csv(DATA/'4.csv').set_index('beer').loc[raw.beer]
    mapping=pd.read_csv(OUT/'feature_mapping.csv');names=mapping[mapping.feature_type=='individual_compound'].feature.tolist()
    targets=yr.columns[2:].tolist();X=raw[names].to_numpy(float);Y=yr[targets].to_numpy(float)
    styles=raw.tasting_category_fine.astype(str).to_numpy();p,t=len(names),len(targets)
    assert (p,t,len(raw))==(217,50,250)
    cols={f:i for i,f in enumerate(names)};ts={t:i for i,t in enumerate(targets)}
    folds=pd.read_csv(TRACK/'output'/'q1'/'cv_folds.csv').set_index('beer').loc[raw.beer].outer_fold.to_numpy()
    ev=pd.read_csv(OUT/'all_compound_target_evidence.csv')
    top=pd.read_csv(OUT/'top3_all_50_dimensions.csv')
    assert len(ev)==p*t and len(top)==150
    assert top.groupby('target').feature.nunique().eq(3).all()
    assert set(top.target)==set(targets) and set(top.feature).issubset(names)
    corr,beta,mr,tops,C,marginal,normal_resid=independent_fit(X,Y,styles)
    ev=ev.set_index(['target','feature']).loc[pd.MultiIndex.from_product([targets,names])].reset_index()
    close(ev.style_adjusted_rank_correlation.to_numpy().reshape(t,p).T,corr)
    close(ev.style_adjusted_rank_ridge_beta.to_numpy().reshape(t,p).T,beta)
    close(ev.imputed_marginal_rank_correlation.to_numpy().reshape(t,p).T,marginal)
    close(ev.mean_rank.to_numpy().reshape(t,p).T,mr)
    for ti,target in enumerate(targets):
        assert top[top.target==target].sort_values('rank').feature.tolist()==[names[f] for f in tops[2,:,ti]]
    signflips=ev.imputed_marginal_rank_correlation*ev.style_adjusted_rank_correlation<0
    assert np.array_equal(signflips,ev.marginal_adjusted_sign_flip)
    checks.append('full_effects_independent_dummy_projection_normal_equations_all_50_top3_and_signs')
    arrays=np.load(OUT/'bootstrap_arrays.npz',allow_pickle=False)
    selection=arrays['selections'];indices=arrays['row_indices'];saved_counts=arrays['counts']
    assert selection.shape==(2,200,3,3,50) and indices.shape==(2,200,250)
    rebuilt_labels=arrays['rebuilt_group_labels']
    assert rebuilt_labels.shape==(2,200,3,p)
    log=pd.read_csv(OUT/'bootstrap_top3_selections.csv.gz')
    assert len(log)==180000
    assert log.groupby(['scheme','bootstrap','method','target']).feature.nunique().eq(3).all()
    counted=np.zeros_like(saved_counts)
    for si,scheme in enumerate(SCHEMES):
        rng=np.random.default_rng(20261023+si)
        strata=[np.flatnonzero(styles==s) for s in np.unique(styles)]
        for b in range(200):
            expected=np.concatenate([rng.choice(ix,len(ix),replace=True) for ix in strata]) if si==0 else rng.integers(0,len(X),size=len(X))
            assert np.array_equal(expected,indices[si,b])
            if si==0:
                assert pd.Series(styles[expected]).value_counts().sort_index().equals(pd.Series(styles).value_counts().sort_index())
        subset=log[log.scheme==scheme]
        for mi,method in enumerate(METHODS):
            sub=subset[subset.method==method]
            encoded=np.asarray([cols[f] for f in sub.feature]).reshape(200,t,3).transpose(0,2,1)
            assert np.array_equal(encoded,selection[si,:,mi])
            for b in range(200):
                for ti in range(t): counted[si,mi,selection[si,b,mi,:,ti],ti]+=1
            col=method+('_stratified_frequency' if si==0 else '_ordinary_frequency')
            close(ev[col].to_numpy().reshape(t,p).T,counted[si,mi]/200)
    assert np.array_equal(counted,saved_counts)
    checks.append('all_400_bootstrap_indices_seeds_strata_and_180000_logged_selections_frequencies')
    reference={h:independent_groups(C,h) for h in THRESHOLDS}
    membership=pd.read_csv(OUT/'reference_group_membership.csv')
    assert len(membership)==3*p
    for hi,h in enumerate(THRESHOLDS):
        for g,members in enumerate(reference[h][1]):
            sub=membership[(membership.abs_rho_threshold==h)&(membership.group==group_name(h,g))]
            assert sub.feature.tolist()==[names[f] for f in members]
    for si in range(2):
        for b in range(3):
            ix=indices[si,b];result=independent_fit(X[ix],Y[ix],styles[ix])
            assert np.array_equal(result[3],selection[si,b]),(si,b,'bootstrap replay')
            for hi,h in enumerate(THRESHOLDS):
                assert np.array_equal(independent_groups(result[4],h)[0],rebuilt_labels[si,b,hi])
    checks.append('six_bootstrap_fits_replayed_and_all_reference_complete_link_group_diameters')
    matches=pd.read_csv(OUT/'bootstrap_group_matches.csv.gz')
    groupev=pd.read_csv(OUT/'all_group_target_evidence.csv').set_index(['abs_rho_threshold','group','target'])
    match_index={(s,b,h):v.reset_index(drop=True) for (s,b,h),v in matches.groupby(['scheme','bootstrap','abs_rho_threshold'],sort=False)}
    max_match_error=0.0
    for si,scheme in enumerate(SCHEMES):
        for hi,h in enumerate(THRESHOLDS):
            labels,rg=reference[h]
            fc=np.zeros((3,len(rg),t),dtype=int);mc=fc.copy()
            for b in range(200):
                local=rebuilt_labels[si,b,hi];nlocal=int(local.max()+1)
                # Independent contingency-table overlap, no producer matching function.
                overlap=np.bincount(labels*nlocal+local,minlength=len(rg)*nlocal).reshape(len(rg),nlocal)
                refsize=np.bincount(labels);localsize=np.bincount(local)
                J=overlap/(refsize[:,None]+localsize[None,:]-overlap)
                best=np.argmax(J,axis=1);rev=np.argmax(J,axis=0)
                tab=match_index[scheme,b,h]
                assert tab.reference_group.tolist()==[group_name(h,g) for g in range(len(rg))]
                assert np.array_equal(tab.rebuilt_group_index_0_based,best)
                close(tab.jaccard,J[np.arange(len(rg)),best])
                max_match_error=max(max_match_error,float(np.max(np.abs(tab.jaccard-J[np.arange(len(rg)),best]))))
                assert np.array_equal(tab.reference_size,refsize)
                assert np.array_equal(tab.rebuilt_size,localsize[best])
                assert np.array_equal(tab.intersection,overlap[np.arange(len(rg)),best])
                assert np.array_equal(tab.best_tie_count,np.isclose(J,J[np.arange(len(rg)),best][:,None],atol=1e-12).sum(axis=1))
                assert np.array_equal(tab.reference_split_count,(overlap>0).sum(axis=1))
                assert np.array_equal(tab.rebuilt_merge_count,(overlap[:,best]>0).sum(axis=0))
                assert np.array_equal(tab.mutual_best,rev[best]==np.arange(len(rg)))
                assert np.array_equal(tab.exact_membership,J[np.arange(len(rg)),best]==1)
                for mi in range(3):
                    selected=selection[si,b,mi]
                    # Each target has three candidate slots. A set is counted once.
                    local_selected=local[selected];ref_selected=labels[selected]
                    for g in range(len(rg)):
                        fc[mi,g]+=np.any(ref_selected==g,axis=0)
                        mc[mi,g]+=np.any(local_selected==best[g],axis=0)
            for g,members in enumerate(rg):
                tab=groupev.loc[(h,group_name(h,g))].loc[targets]
                for mi,method in enumerate(METHODS):
                    close(tab[scheme+'_'+method+'_fixed_any_frequency'],fc[mi,g]/200)
                    close(tab[scheme+'_'+method+'_rebuilt_matched_any_frequency'],mc[mi,g]/200)
    checks.append('all_rebuilt_group_matches_uncertainty_fields_and_fixed_matched_any_member_frequencies')
    # Refit all five nonlinear forests and replay every saved within-style column/group permutation.
    nonlinear=np.load(OUT/'nonlinear_arrays.npz',allow_pickle=False)
    maps=pd.read_csv(OUT/'permutation_row_mappings.csv.gz')
    effective=pd.read_csv(OUT/'permutation_effective_counts.csv.gz').set_index(['fold','kind','id','style'])
    preprocess=json.loads((OUT/'nonlinear_train_preprocessing.json').read_text())
    metrics=json.loads((OUT/'summary.json').read_text())
    perm_max_error=0.0;changed_cells=0;map_count=0
    groups=reference[.7][1]
    for fold in range(1,6):
        fi=fold-1;tr=np.flatnonzero(folds!=fold);te=np.flatnonzero(folds==fold)
        med=np.nanmedian(X[tr],axis=0);mu=Y[tr].mean(0);sd=Y[tr].std(0,ddof=0);sd=np.where(sd>1e-12,sd,1)
        prep=preprocess[fi]
        assert prep['training_beers']==raw.beer.iloc[tr].tolist() and prep['test_beers']==raw.beer.iloc[te].tolist()
        close(prep['X_median'],med);close(prep['Y_mean'],mu);close(prep['Y_sd'],sd)
        train=np.where(np.isnan(X[tr]),med,X[tr]);test=np.where(np.isnan(X[te]),med,X[te])
        yt=(Y[te]-mu)/sd
        model=ExtraTreesRegressor(n_estimators=64,min_samples_leaf=3,max_features=.7,random_state=20261023,n_jobs=1)
        model.fit(train,(Y[tr]-mu)/sd)
        basepred=model.predict(test);loss=np.mean((basepred-yt)**2,axis=0)
        close(basepred*sd+mu,nonlinear['predictions'][te]);close(nonlinear['mean_predictions'][te],np.broadcast_to(mu,(len(te),t)))
        foldmap=maps[maps.fold==fold]
        bytestbeer={int(beer):i for i,beer in enumerate(raw.beer.iloc[te])}
        individual_perm=[]
        # Same exact RNG schedule can be checked without the producer's make_permutation helper.
        rng=np.random.default_rng(20261023+10000+fold)
        strata=[np.flatnonzero(styles[te]==s) for s in np.unique(styles[te])]
        def next_perm():
            perm=np.arange(len(te))
            for ix in strata: perm[ix]=rng.permutation(ix)
            return perm
        for kind in ['individual','reference_group']:
            items=[(names[f],[f],f) for f in range(p)] if kind=='individual' else [(group_name(.7,g),members,g) for g,members in enumerate(groups)]
            for identity,members,index in items:
                if kind=='reference_group' and len(members)==1:
                    expected=individual_perm[int(members[0])]
                else:
                    expected=next_perm()
                if kind=='individual': individual_perm.append(expected)
                rows=foldmap[(foldmap.kind==kind)&(foldmap.id==identity)]
                assert rows.destination_beer.tolist()==raw.beer.iloc[te].tolist()
                perm=np.asarray([bytestbeer[int(b)] for b in rows.source_beer])
                assert np.array_equal(perm,expected)
                assert np.array_equal(np.sort(perm),np.arange(len(te)))
                assert np.array_equal(styles[te],styles[te][perm])
                assert np.array_equal(rows.assigned_row_moved,perm!=np.arange(len(te)))
                altered=test.copy();altered[:,members]=test[perm][:,members]
                different=altered[:,members]!=test[:,members]
                for style in np.unique(styles[te]):
                    ii=np.flatnonzero(styles[te]==style)
                    audit=effective.loc[(fold,kind,identity,style)]
                    assert int(audit.style_n)==len(ii) and int(audit.n_columns)==len(members)
                    assert int(audit.assigned_rows_moved)==int((perm[ii]!=ii).sum())
                    assert int(audit.rows_with_changed_values)==int(different[ii].any(axis=1).sum())
                    assert int(audit.changed_cells)==int(different[ii].sum())
                    assert bool(audit.singleton_unperturbable)==(len(ii)==1)
                    changed_cells+=int(audit.changed_cells)
                effect=np.mean((model.predict(altered)-yt)**2,axis=0)-loss
                actual=nonlinear['individual'][fi,index] if kind=='individual' else nonlinear['groups'][fi,index]
                close(effect,actual);perm_max_error=max(perm_max_error,float(np.max(np.abs(effect-actual))))
                if kind=='reference_group' and len(members)==1:
                    close(actual,nonlinear['individual'][fi,int(members[0])])
                map_count+=len(te)
        print('validation nonlinear fold %d/5 replayed'%fold,flush=True)
    assert map_count==len(maps)
    style_table=pd.read_csv(OUT/'permutation_style_counts.csv')
    assert int(style_table.singleton_unperturbable_n.sum())==metrics['nonlinear']['unperturbable_rows_in_test_folds']
    assert int((nonlinear['individual'].mean(0)<0).sum())==metrics['nonlinear']['individual_negative_mean_impacts']
    assert int((nonlinear['groups'].mean(0)<0).sum())==metrics['nonlinear']['group_negative_mean_impacts']
    close(r2_score(Y,nonlinear['predictions'],multioutput='uniform_average'),metrics['nonlinear']['forest_pooled_macro_R2'])
    close(ev.nonlinear_mean_delta_MSE.to_numpy().reshape(t,p).T,nonlinear['individual'].mean(0))
    close(ev.nonlinear_delta_MSE_fold_sd.to_numpy().reshape(t,p).T,nonlinear['individual'].std(0,ddof=1))
    checks.append('all_five_forests_train_preprocessing_oof_predictions_and_all_permutation_impacts_replayed')
    checks.append('every_permutation_row_mapping_effective_counts_singletons_negative_impacts_and_exact_rng')
    for filename,key,dim in [('nonlinear_individual_fold_importance.csv.gz','individual',p),('nonlinear_group_fold_importance.csv.gz','groups',len(groups))]:
        frame=pd.read_csv(OUT/filename)
        assert len(frame)==5*dim*t
        close(frame.delta_train_standardized_MSE.to_numpy().reshape(5,dim,t),nonlinear[key])
    controls=pd.read_csv(OUT/'chemical_prior_audit_and_counterexamples.csv')
    sources=json.loads((OUT/'chemical_source_ledger.json').read_text())
    assert len(controls)==sum(len(s['targets']) for s in sources)==27
    for _,r in controls.iterrows():
        prior=next(s for s in sources if s['source_id']==r.chemical_prior_id)
        assert r.feature==prior['feature'] and r.target in prior['targets'] and r.prior_url==prior['source_url']
        assert bool(r.counterexample_not_top3)==(r.consensus_rank>3)
    assert int(controls.counterexample_not_top3.sum())==metrics['chemical_priors_not_top3']
    checks.append('nonlinear_long_tables_all_chemical_priors_source_urls_and_negative_results_retained')
    result=dict(status='PASS',checks=checks,n_checks=len(checks),n_candidates=p,n_targets=t,
                n_primary_top3=len(top),bootstrap_selection_rows=len(log),
                bootstrap_fit_replays=6,bootstrap_group_match_rows=len(matches),
                permutation_mapping_rows=len(maps),permutation_models_replayed=5,
                permutation_items_replayed=int(len(maps)/50),
                independently_recounted_changed_cells=changed_cells,
                normal_equation_max_residual=normal_resid,group_matching_max_error=max_match_error,
                permutation_impact_max_error=perm_max_error,
                protocol_sha256=HASH,validator_sha256=digest(__file__),
                elapsed_seconds=time.time()-started,
                boundary='Same-sample numerical validation only; not external, causal, chemical efficacy or sensory validation.')
    (OUT/'validation.json').write_text(json.dumps(result,ensure_ascii=False,indent=2,allow_nan=False)+'\n',encoding='utf-8')
    print(json.dumps(result,ensure_ascii=False,indent=2),flush=True)


if __name__=='__main__':
    with threadpool_limits(limits=1): validate()
