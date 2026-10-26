#!/usr/bin/python3
"""Independent full 400-bootstrap and five-fold/permutation Q2 recomputation."""
import json
import numpy as np
import pandas as pd
from scipy import stats,linalg
from scipy.cluster.hierarchy import linkage,fcluster
from scipy.spatial.distance import squareform
from sklearn.ensemble import ExtraTreesRegressor
from audit_common import OUT,SEED,inputs,verify_manifest,metrics

METHODS=['style_rank_correlation','style_rank_ridge','consensus']
SCHEMES=['style_stratified','ordinary_pairs']
THRESHOLDS=[.6,.7,.8]


def fit_independent(X,Y,style):
    def ranks(a):
        filled=np.where(np.isnan(a),np.nanmedian(a,axis=0),a)
        r=stats.rankdata(filled,axis=0,method='average');r=r-r.mean(0)
        scale=np.sqrt((r*r).mean(0))
        return r/np.where(scale>1e-12,scale,1.)
    x,y=ranks(X),ranks(Y)
    style_levels,ix=np.unique(style,return_inverse=True)
    S=np.eye(len(style_levels))[ix]
    mx=np.einsum('ni,nj->ij',S,x,optimize=False)/S.sum(0)[:,None]
    my=np.einsum('ni,nj->ij',S,y,optimize=False)/S.sum(0)[:,None]
    xr=x-mx[ix];yr=y-my[ix]
    cross=linalg.blas.dgemm(1.,xr.T,yr)
    den=np.sqrt((xr*xr).sum(0))[:,None]*np.sqrt((yr*yr).sum(0))[None,:]
    rho=np.divide(cross,den,out=np.zeros_like(cross),where=den>1e-12)
    beta=linalg.solve(linalg.blas.dgemm(1.,xr.T,xr)+25*np.eye(X.shape[1]),cross,assume_a='pos')
    marginal=linalg.blas.dgemm(1.,x.T,y)/len(x)
    C=np.clip(linalg.blas.dgemm(1.,x.T,x)/len(x),-1,1);np.fill_diagonal(C,1.)
    def order(score):
        return np.stack([np.lexsort((np.arange(len(score)),-score[:,j])) for j in range(score.shape[1])],axis=1)
    o1,o2=order(abs(rho)),order(abs(beta));r1=np.empty_like(o1);r2=np.empty_like(o2)
    for j in range(Y.shape[1]):r1[o1[:,j],j]=np.arange(1,len(X[0])+1);r2[o2[:,j],j]=np.arange(1,len(X[0])+1)
    meanrank=(r1+r2)/2.;o3=order(-meanrank)
    return dict(rho=rho,beta=beta,marginal=marginal,C=C,meanrank=meanrank,tops=np.array([o1[:3],o2[:3],o3[:3]]))


def cluster(C,h):
    d=np.clip(1-abs(C),0,1);np.fill_diagonal(d,0)
    labels=fcluster(linkage(squareform(d,checks=False),method='complete'),t=1-h,criterion='distance')
    groups=sorted([np.flatnonzero(labels==k) for k in np.unique(labels)],key=lambda g:int(g[0]))
    canonical=np.zeros(len(C),dtype=int)
    for k,g in enumerate(groups):canonical[g]=k
    return canonical,groups


def gid(h,k):return 'G%02d_%03d'%(round(100*h),k+1)


def run(c):
    verify_manifest(c,'q2');raw,panel,features,targets=inputs();base=OUT/'q2'
    mapping=pd.read_csv(OUT.parent/'q2/feature_mapping.csv').fillna('')
    names=mapping.loc[mapping.feature_type=='individual_compound','feature'].tolist()
    X,Y=raw[names].to_numpy(float),panel[targets].to_numpy(float);style=raw.tasting_category_fine.to_numpy(str)
    c.check('217_compounds_not_metadata_or_aggregate',len(names)==217 and not set(names)&{'beer','beer_id','tasting_category_fine','kcalperc','esters_sum','aroma_hops_sum','acids_sum','sulfur_sum'})
    model=fit_independent(X,Y,style);refs={h:cluster(model['C'],h) for h in THRESHOLDS}
    evidence=pd.read_csv(base/'all_compound_target_evidence.csv');top=pd.read_csv(base/'top3_all_50_dimensions.csv')
    expected=[];expected_top=[]
    for j,t in enumerate(targets):
        for k,f in enumerate(names):expected.append(dict(target=t,feature=f,style_adjusted_rank_correlation=model['rho'][k,j],style_adjusted_rank_ridge_beta=model['beta'][k,j],imputed_marginal_rank_correlation=model['marginal'][k,j],mean_rank=model['meanrank'][k,j]))
        for rank,k in enumerate(model['tops'][2,:,j],1):expected_top.append(dict(target=t,rank=rank,feature=names[k]))
    c.table('all10850_signed_effects_and_consensus',evidence,pd.DataFrame(expected),['target','feature'],list(expected[0].keys())[2:])
    c.table('150_full_candidate_Top3',top,pd.DataFrame(expected_top),['target','rank'],['feature'])
    arr=np.load(base/'bootstrap_arrays.npz',allow_pickle=False);counts=np.zeros((2,3,217,50),int);positive=np.zeros((2,2,217,50),int)
    fixed={};matched={};matches=[];selection_rows=[];selection_ok=True;cluster_ok=True;draw_ok=True
    for si in range(2):
        for hi,h in enumerate(THRESHOLDS):fixed[si,hi]=np.zeros((3,len(refs[h][1]),50),int);matched[si,hi]=np.zeros_like(fixed[si,hi])
    for si,scheme in enumerate(SCHEMES):
        rng=np.random.default_rng(SEED+si);stylegroups=[np.flatnonzero(style==s) for s in np.unique(style)]
        for b in range(200):
            draw=np.concatenate([rng.choice(g,size=len(g),replace=True) for g in stylegroups]) if si==0 else rng.integers(0,len(X),size=len(X))
            draw_ok &= np.array_equal(draw,arr['row_indices'][si,b])
            m=fit_independent(X[draw],Y[draw],style[draw]);selection_ok &= np.array_equal(m['tops'],arr['selections'][si,b])
            positive[si,0] += m['rho']>0;positive[si,1] += m['beta']>0
            mask=np.zeros((3,217,50),bool)
            for method in range(3):
                for j,t in enumerate(targets):
                    kk=m['tops'][method,:,j];counts[si,method,kk,j]+=1;mask[method,kk,j]=True
                    for rank,k in enumerate(kk,1):selection_rows.append((scheme,b,METHODS[method],t,rank,names[k]))
            for hi,h in enumerate(THRESHOLDS):
                labs,rebuilt=cluster(m['C'],h);cluster_ok &= np.array_equal(labs,arr['rebuilt_group_labels'][si,b,hi])
                ref=refs[h][1]
                R=np.zeros((len(ref),217),int);B=np.zeros((len(rebuilt),217),int)
                for g,ii in enumerate(ref):R[g,ii]=1
                for g,ii in enumerate(rebuilt):B[g,ii]=1
                overlap=R@B.T;J=overlap/(R.sum(1)[:,None]+B.sum(1)[None,:]-overlap)
                best=J.argmax(1);reverse=J.argmax(0)
                for g,ii in enumerate(ref):
                    bg=int(best[g]);fixed[si,hi][:,g]+=mask[:,ii].any(1);matched[si,hi][:,g]+=mask[:,rebuilt[bg]].any(1)
                    matches.append((scheme,b,h,gid(h,g),bg,len(ii),len(rebuilt[bg]),int(overlap[g,bg]),J[g,bg],int(np.isclose(J[g],J[g,bg],atol=1e-12).sum()),int((overlap[g]>0).sum()),int((overlap[:,bg]>0).sum()),bool(reverse[bg]==g),bool(J[g,bg]==1.)))
        print('Independent Q2 200 fits:',scheme,flush=True)
    c.check('all400_seeded_draws_and_stratification',draw_ok)
    c.check('all400_resampled_refits_all_candidate_selections',selection_ok)
    c.check('all1200_rebuilt_complete_link_groupings',cluster_ok)
    c.equal('all217x50x3x2_selection_counts',arr['counts'],counts)
    c.equal('all217x50x2x2_signed_frequencies',arr['positive_sign_counts'],positive)
    logexpected=pd.DataFrame(selection_rows,columns=['scheme','bootstrap','method','target','rank','feature'])
    c.table('all180000_selection_log_rows',pd.read_csv(base/'bootstrap_top3_selections.csv.gz'),logexpected,['scheme','bootstrap','method','target','rank'],['feature'])
    matchcolumns=['scheme','bootstrap','abs_rho_threshold','reference_group','rebuilt_group_index_0_based','reference_size','rebuilt_size','intersection','jaccard','best_tie_count','reference_split_count','rebuilt_merge_count','mutual_best','exact_membership']
    c.table('all_bootstrap_group_match_logs',pd.read_csv(base/'bootstrap_group_matches.csv.gz'),pd.DataFrame(matches,columns=matchcolumns),matchcolumns[:4],matchcolumns[4:])
    index=evidence.set_index(['feature','target']).reindex(pd.MultiIndex.from_product([names,targets]))
    for si,scheme in enumerate(['stratified','ordinary']):
        for mi,method in enumerate(METHODS):c.equal('complete_exported_frequency/'+scheme+'/'+method,index[method+'_'+scheme+'_frequency'].to_numpy().reshape(217,50),counts[si,mi]/200.)
    groupev=pd.read_csv(base/'all_group_target_evidence.csv').set_index(['abs_rho_threshold','group','target'])
    for hi,h in enumerate(THRESHOLDS):
        ix=pd.MultiIndex.from_product([[h],[gid(h,k) for k in range(len(refs[h][1]))],targets]);g=groupev.reindex(ix)
        for si,scheme in enumerate(SCHEMES):
            for mi,method in enumerate(METHODS):
                prefix=scheme+'_'+method
                c.equal('group_frequency/%s/%s/fixed'%(h,prefix),g[prefix+'_fixed_any_frequency'].to_numpy().reshape(len(refs[h][1]),50),fixed[si,hi][mi]/200.)
                c.equal('group_frequency/%s/%s/matched'%(h,prefix),g[prefix+'_rebuilt_matched_any_frequency'].to_numpy().reshape(len(refs[h][1]),50),matched[si,hi][mi]/200.)
    fold=pd.read_csv(OUT.parent/'q1/cv_folds.csv').set_index('beer').loc[raw.beer].outer_fold.to_numpy(int)
    arrnl=np.load(base/'nonlinear_arrays.npz',allow_pickle=False);effects=np.zeros((5,217,50));geffects=np.zeros((5,len(refs[.7][1]),50));oof=np.zeros_like(Y)
    mappingrows=[];effective=[];losses=[];preprocessing=json.loads((base/'nonlinear_train_preprocessing.json').read_text())
    groups=refs[.7][1]
    for f in range(1,6):
        tr,te=np.flatnonzero(fold!=f),np.flatnonzero(fold==f)
        median=np.nanmedian(X[tr],axis=0);train=np.where(np.isnan(X[tr]),median,X[tr]);test=np.where(np.isnan(X[te]),median,X[te])
        mu,sd=Y[tr].mean(0),Y[tr].std(0);sd=np.where(sd>1e-12,sd,1.)
        reg=ExtraTreesRegressor(n_estimators=64,min_samples_leaf=3,max_features=.7,random_state=SEED,n_jobs=1).fit(train,(Y[tr]-mu)/sd)
        pred=reg.predict(test);truth=(Y[te]-mu)/sd;baseline=np.mean((pred-truth)**2,axis=0);oof[te]=pred*sd+mu
        c.equal('nonlinear%d/train_only_X_median'%f,preprocessing[f-1]['X_median'],median)
        c.equal('nonlinear%d/train_only_Y_sd'%f,preprocessing[f-1]['Y_sd'],sd)
        c.equal('nonlinear%d/train_only_Y_mean'%f,preprocessing[f-1]['Y_mean'],mu)
        c.equal('nonlinear%d/train_beer_roles'%f,preprocessing[f-1]['training_beers'],raw.beer.to_numpy()[tr])
        rng=np.random.default_rng(SEED+10000+f);strata=[(s,np.flatnonzero(style[te]==s)) for s in np.unique(style[te])];perms=[]
        def permute():
            perm=np.arange(len(te))
            for s,ii in strata:perm[ii]=rng.permutation(ii)
            return perm
        def record(kind,identity,members,perm):
            changed=test[:,members]!=test[perm][:,members]
            for s,ii in strata:effective.append((f,kind,identity,s,len(ii),len(members),int((perm[ii]!=ii).sum()),int(changed[ii].any(1).sum()),int(changed[ii].sum()),len(ii)==1))
            for k,source in enumerate(perm):mappingrows.append((f,kind,identity,int(raw.beer.iloc[te[k]]),int(raw.beer.iloc[te[source]]),style[te[k]],bool(k!=source)))
        for k,name in enumerate(names):
            perm=permute();perms.append(perm);changed=test.copy();changed[:,k]=test[perm,k]
            effects[f-1,k]=np.mean((reg.predict(changed)-truth)**2,axis=0)-baseline
            record('individual',name,[k],perm)
        for g,ii in enumerate(groups):
            if len(ii)==1:perm=perms[ii[0]];geffects[f-1,g]=effects[f-1,ii[0]]
            else:
                perm=permute();changed=test.copy();changed[:,ii]=test[perm][:,ii]
                geffects[f-1,g]=np.mean((reg.predict(changed)-truth)**2,axis=0)-baseline
            record('reference_group',gid(.7,g),ii,perm)
        for j,t in enumerate(targets):losses.append(dict(fold=f,target=t,baseline_train_standardized_MSE=baseline[j],mean_train_standardized_MSE=np.mean(truth[:,j]**2)))
    c.equal('all_five_forest_OOF_predictions',arrnl['predictions'],oof)
    c.equal('all54250_individual_permutation_losses',arrnl['individual'],effects)
    c.equal('all45500_group_permutation_losses',arrnl['groups'],geffects)
    c.table('all_permutation_row_mappings',pd.read_csv(base/'permutation_row_mappings.csv.gz'),pd.DataFrame(mappingrows,columns=['fold','kind','id','destination_beer','source_beer','style','assigned_row_moved']),['fold','kind','id','destination_beer'],['source_beer','style','assigned_row_moved'])
    ec=['fold','kind','id','style','style_n','n_columns','assigned_rows_moved','rows_with_changed_values','changed_cells','singleton_unperturbable']
    c.table('all_effective_perturbation_counts',pd.read_csv(base/'permutation_effective_counts.csv.gz'),pd.DataFrame(effective,columns=ec),ec[:4],ec[4:])
    c.table('all_forest_baseline_fold_losses',pd.read_csv(base/'nonlinear_fold_losses.csv'),pd.DataFrame(losses),['fold','target'],['baseline_train_standardized_MSE','mean_train_standardized_MSE'])
    summary=json.loads((base/'summary.json').read_text());selectedfreq=np.array([counts[0,2,k,j]/200. for j in range(50) for k in model['tops'][2,:,j]])
    recomputed=dict(primary_top3_mean_frequency=float(selectedfreq.mean()),primary_top3_median_frequency=float(np.median(selectedfreq)),primary_top3_frequency_ge_half=int((selectedfreq>=.5).sum()),all_sign_reversals=int((model['marginal']*model['rho']<0).sum()))
    for key,value in recomputed.items():c.equal('reported_summary/'+key,summary[key],value)
    c.equal('negative_permutation_impacts_retained',summary['nonlinear']['individual_negative_mean_impacts'],int((effects.mean(0)<0).sum()))
    c.equal('forest_RMSE',summary['nonlinear']['forest_pooled_RMSE'],float(np.sqrt(np.mean((Y-oof)**2))))
    c.numbers.update(recomputed,negative_mean_individual_impacts=int((effects.mean(0)<0).sum()),independent_bootstrap_refits=400,independent_nonlinear_refits=5,independent_permutation_replays=5*(217+len(groups)))
