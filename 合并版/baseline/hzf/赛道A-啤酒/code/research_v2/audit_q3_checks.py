#!/usr/bin/python3
"""Full Q3 independent replay driver, with no author-module imports."""
import hashlib
import json
import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from scipy.spatial.distance import pdist
from audit_common import OUT,SEED,inputs,verify_manifest,distance,energy,dump
from audit_q3 import Generator,Aggregate,Numeric,CONFIGS,TARGETS,DEFECTS,AGG,corr


def run_impl(c):
    verify_manifest(c,'q3');raw,panel,features,targets=inputs();base=OUT/'q3';numeric=Numeric()
    audit=pd.read_csv(OUT.parent/'q3/scale_threshold_audit.csv');membership=pd.read_csv(base/'split_membership.csv');legacy=pd.read_csv(OUT.parent/'q3/split_membership.csv')
    c.check('all_exact_legacy_2250_role_rows_and_order',membership.equals(legacy))
    c.check('all9_partitions_unique_and_complete',membership.split.nunique()==9 and all(len(g)==250 and g.beer.is_unique and set(g.beer)==set(raw.beer) and set(g.role)=={'A_generator','B_recognizer','C_real_holdout'} for _,g in membership.groupby('split')))
    counts=membership[membership.role=='C_real_holdout'].groupby('beer').size();c.check('all250_beers_C_exactly3',len(counts)==250 and counts.eq(3).all())
    index=raw.set_index('beer',drop=False)
    def roles(split):return [index.loc[membership[(membership.split==split)&(membership.role==r)].beer].reset_index(drop=True) for r in ['A_generator','B_recognizer','C_real_holdout']]
    actualmetrics=pd.read_csv(base/'evaluation_by_style.csv');actualsplit=pd.read_csv(base/'evaluation_splits.csv');blocks=pd.read_csv(base/'generation_blocks.csv').set_index(['split','config','style'])
    mclog=pd.read_csv(base/'matched_mc.csv.gz');sampleindex=pd.read_csv(base/'evaluation_sample_index.csv');samples=np.load(base/'evaluation_samples.npz',allow_pickle=False)['native'];savedtrans=np.load(base/'evaluator_transforms.npz',allow_pickle=False)
    metricrows=[];splitrows=[];mcrows=[];aggregates=[];aggres=[];realrows=[];models={};evaluators={};classifiers={};sample_errors=[];hashmatches=0
    for split in range(9):
        a,b,real=roles(split);evaluator=Generator(features,audit,numeric).fit(b[features],b.tasting_category_fine)
        evaluators[split]=evaluator;zb,zc,za=[evaluator.transform(g[features]) for g in [b,real,a]]
        clf=LogisticRegression(C=.03,class_weight='balanced',max_iter=2000,random_state=SEED).fit(zb,b.tasting_category_fine);classifiers[split]=clf
        realpred,_=numeric.classifier(clf,zc)
        for i,row in real.iterrows():realrows.append(dict(split=split,beer=int(row.beer),style=row.tasting_category_fine,prediction=str(realpred[i])))
        for attr in ['center','scale','median','raw_scale']:c.equal('B_only_transform/%d/%s'%(split,attr),savedtrans['split%d_%s'%(split,attr)],getattr(evaluator,attr))
        nearestreal=distance(zc,za).min(1);threshold=.1*np.median(nearestreal)
        aggregate=Aggregate(a,features,audit,split,numeric);aggregates.extend(aggregate.summarize(b,split,'B'));aggregates.extend(aggregate.summarize(real,split,'C'))
        for i,beer in enumerate(a.beer):
            for j,f in enumerate(AGG):aggres.append(dict(split=split,beer=int(beer),feature=f,prediction=aggregate.oof[i,j],observed=a[f].iloc[i],abs_residual_band90=aggregate.band[j]))
        realres=np.vstack([zc[real.tasting_category_fine.to_numpy()==s]-zc[real.tasting_category_fine.to_numpy()==s].mean(0) for s in evaluator.classes]);realcorr=corr(realres)
        for config in CONFIGS:
            gen=Generator(features,audit,numeric,config).fit(a[features],a.tasting_category_fine);rng=np.random.RandomState(SEED+split);local=[];genres=[]
            if config=='main':models[split]=gen
            for si,s in enumerate(gen.classes):
                native,clipped=gen.sample(s,40,rng);g=pd.DataFrame(native,columns=features);zg=evaluator.transform(native)
                aa=za[a.tasting_category_fine.to_numpy()==s];cc=zc[real.tasting_category_fine.to_numpy()==s];nm=len(aa);baseline=energy(aa,cc);refdist=distance(cc,aa).min(1)
                mcseed=np.random.RandomState(SEED+200000+split*1000+si);eds=[];cover=[]
                for draw in range(20):
                    ix=mcseed.choice(40,nm,replace=False);ed=energy(zg[ix],cc);cov=float((distance(cc,zg[ix]).min(1)<=refdist).mean());eds.append(ed);cover.append(cov)
                    mcrows.append(dict(split=split,config=config,style=s,draw=draw,n_match=nm,matched_ED=ed,baseline_ED=baseline,matched_coverage=cov,indices=';'.join(str(k) for k in ix)))
                pred,_=numeric.classifier(clf,zg);nearest=distance(zg,za).min(1);div=pdist(zg).mean()/np.sqrt(231);realdiv=pdist(cc).mean()/np.sqrt(231) if len(cc)>1 else np.nan;support=gen.transform(native)
                row=dict(split=split,config=config,style=s,n_A=nm,n_B=int((b.tasting_category_fine==s).sum()),n_C=len(cc),n_generated=40,matched_ED=np.mean(eds),matched_ED_mcSD=np.std(eds,ddof=1),baseline_ED=baseline,all40_ED=energy(zg,cc),generated_recognition=float((pred==s).mean()),real_C_recognition=float((realpred[real.tasting_category_fine.to_numpy()==s]==s).mean()),diversity=div,real_diversity=realdiv,diversity_ratio=div/realdiv if realdiv>0 else np.nan,matched_coverage=np.mean(cover),all40_coverage=float((distance(cc,zg).min(1)<=refdist).mean()),G_to_A_nearest_mean=nearest.mean(),C_to_A_nearest_mean=nearestreal.mean(),C_to_A_nearest_median=np.median(nearestreal),near_copy_threshold=threshold,exact_copy_rate=float((nearest<1e-8).mean()),near_copy_rate=float((nearest<threshold).mean()) if threshold>0 and np.isfinite(threshold) else np.nan,clipping=clipped,finite_coordinate_fraction=np.isfinite(native).mean(),support_violation_fraction=((support<gen.low-1e-8)|(support>gen.high+1e-8)).mean())
                metricrows.append(row);local.append(row);genres.append(zg-zg.mean(0));aggregates.extend(aggregate.summarize(g,split,'G',config,s))
                nativehash=np.array(native,dtype='<f8',order='C',copy=True);nativehash[np.isnan(nativehash)]=np.nan
                hashmatches += hashlib.sha256(nativehash.tobytes()).hexdigest()==blocks.loc[(split,config,s),'array_sha256']
                if s in TARGETS:
                    ids=sampleindex.index[(sampleindex.split==split)&(sampleindex.config==config)&(sampleindex['style']==s)].to_numpy()
                    c.equal('retained_target_profiles/%d/%s/%s'%(split,config,s),samples[ids],native[:5])
            gcorr=corr(np.vstack(genres));mask=np.triu(np.ones((231,231),bool),1)&np.isfinite(realcorr)&np.isfinite(gcorr)
            primary=[r for r in local if r['style'] in TARGETS]
            sr=dict(split=split,config=config,primary_matched_ED=np.mean([r['matched_ED'] for r in primary]),primary_matched_baseline=np.mean([r['baseline_ED'] for r in primary]),correlation_MAE=np.mean(abs(realcorr[mask]-gcorr[mask])),correlation_pairs=mask.sum())
            for key in ['generated_recognition','diversity_ratio','exact_copy_rate','near_copy_rate','matched_ED','baseline_ED','clipping']:sr[key]=np.nanmean([r[key] for r in local])
            splitrows.append(sr)
        print('Independent Q3 generated all10 configs, split',split,flush=True)
    expectedmetrics=pd.DataFrame(metricrows);expectedsplit=pd.DataFrame(splitrows)
    c.table('all1980_style_distribution_recognition_copy_support_metrics',actualmetrics,expectedmetrics,['split','config','style'],list(expectedmetrics.columns[3:]))
    c.table('all90_split_primary_macro_and_structure_metrics',actualsplit,expectedsplit,['split','config'],list(expectedsplit.columns[2:]))
    c.table('all39600_matched_MC_draws',mclog,pd.DataFrame(mcrows),['split','config','style','draw'],['n_match','matched_ED','baseline_ED','matched_coverage','indices'])
    c.table('independent_real_C_classifier_predictions',pd.read_csv(base/'real_holdout_predictions.csv'),pd.DataFrame(realrows),['split','beer'],['style','prediction'])
    c.table('all_A_inner_aggregate_residuals',pd.read_csv(base/'aggregate_A_inner_residuals.csv.gz'),pd.DataFrame(aggres),['split','beer','feature'],['prediction','observed','abs_residual_band90'])
    aa=pd.read_csv(base/'aggregate_diagnostics.csv.gz').fillna({'config':'','style':'all'})
    c.table('all_empirical_aggregate_diagnostics',aa,pd.DataFrame(aggregates),['split','role','config','style','feature'],['n_observed','mean_abs_residual','mean_abs_standardized_residual','outside_A_inner90_fraction','A_inner_abs_residual_band90'])
    c.check('all_generation_block_hash_rows_accounted',len(blocks)==1980 and len(expectedmetrics)==1980)
    c.check('all79200_independently_rebuilt_profile_hashes_exact',hashmatches==1980,dict(matching_blocks=int(hashmatches),expected_blocks=1980))
    c.numbers['independently_bit_identical_generation_blocks']=int(hashmatches)
    fullprofiles=np.load(base/'final_generated_profiles.npz',allow_pickle=False)['native'];fullindex=pd.read_csv(base/'final_generated_index.csv');full_expected=[]
    for config in CONFIGS:
        gen=Generator(features,audit,numeric,config).fit(raw[features],raw.tasting_category_fine);rng=np.random.RandomState(SEED)
        for s in TARGETS:full_expected.extend(gen.sample(s,200,rng)[0])
    c.equal('all6000_full_data_profiles_replayed',fullprofiles,np.asarray(full_expected))
    c.check('nonbootstrap_final_profiles_finite',np.isfinite(fullprofiles[fullindex.config!='style_bootstrap']).all())
    c.equal('empirical_bootstrap_copy_positive_control',expectedmetrics.loc[expectedmetrics.config=='style_bootstrap','exact_copy_rate'],np.ones(198))
    full=Generator(features,audit,numeric).fit(raw[features],raw.tasting_category_fine);models[-1]=full;evaluators[-1]=full
    classifiers[-1]=LogisticRegression(C=.03,class_weight='balanced',max_iter=2000,random_state=SEED).fit(full.transform(raw[features]),raw.tasting_category_fine)
    cand=pd.read_csv(base/'migration_candidates.csv.gz')
    with np.load(base/'migration_profiles.npz',allow_pickle=False) as compressed:
        profiles={key:compressed[key] for key in ['unprojected','conditioned','repaired']}
    defects=pd.read_csv(base/'migration_defects.csv.gz');meta=pd.read_csv(OUT/'evidence/protected_defect_units_thresholds.csv').set_index('field')
    c.check('all2816_candidates_44_source_occurrences_64_each',len(cand)==2816 and cand.groupby(['split','source_beer']).size().eq(64).all() and cand.groupby(['split','source_beer']).ngroups==44)
    c.check('all_migration_array_shapes',all(profiles[k].shape==(2816,231) for k in ['unprojected','conditioned','repaired']))
    expected_sources={(-1,int(beer)) for beer in raw.loc[raw.tasting_category_fine=='Pils/Lager','beer']}
    for split in range(9):
        cc=roles(split)[2]
        expected_sources.update((split,int(beer)) for beer in cc.loc[cc.tasting_category_fine=='Pils/Lager','beer'])
    c.check('migration_evaluation_sources_only_C_plus_descriptive_full11',set(cand.groupby(['split','source_beer']).groups)==expected_sources)
    expectedcand=[];expecteddef=[];budgetrows=[];selectedrows=[];solver_rows=[];objectives_error=0.;condition_error=0.;repair_error=0.;unprojected_error=0.
    grid=[(0.,1.)]+[(float(a),r) for a in list(np.arange(1,21)/20.)+[1.25] for r in [0.,.5,1.]]
    for (split,beer),group in cand.groupby(['split','source_beer'],sort=False):
        split,beer=int(split),int(beer);m=models[split];original=index.loc[[beer],features].to_numpy(float);z=m.transform(original)[0];mt,ms=m.means['Tripel'],m.means['Pils/Lager'];direction=mt-ms;dn=np.linalg.norm(direction)
        ix=np.array([features.index(f) for f in DEFECTS]);capnative=original.copy();unknown=np.isnan(original[0,ix]);capnative[0,ix[unknown]]=0.;cap=m.transform(capnative)[0,ix]
        precision=np.linalg.inv(m.cov[np.ix_(ix,ix)]);adjustment=numeric.product(m.cov[:,ix],precision,'Migration_conditional_adjustment')
        local=[];allobj=[];feasible=[];native_rows=[]
        c.equal('candidate_grid/%d/%d'%(split,beer),group[['alpha','rho']].to_numpy(),np.asarray(grid))
        for gi,row in group.iterrows():
            ci=int(row.candidate_index);native=profiles['repaired'][gi];u_native=profiles['unprojected'][gi];conditioned=profiles['conditioned'][gi];v=m.transform(native[None,:])[0]
            diff=(v-mt)-(z-ms)
            if dn>1e-15:diff=diff-(diff@direction)/(dn*dn)*direction
            obj=np.array([np.linalg.norm(v-mt),np.linalg.norm(v-z),np.linalg.norm(diff)])/np.sqrt(231)
            objectives_error=max(objectives_error,float(abs(obj-row[['dT','dChange','dID']].to_numpy(float)).max()))
            if ci==0:
                c.equal('exact_NA_source_fallback/%d/%d'%(split,beer),native,original[0],rtol=0,atol=0)
            else:
                u=(1-row.alpha)*z+row.alpha*(mt+row.rho*(z-ms));expectedu=m.inverse(u[None,:])[0]
                unprojected_error=max(unprojected_error,float(np.nanmax(abs(expectedu-u_native))))
                # Algebraically undo inverse(), WITHOUT the forward nonnegative clamp.
                # Intermediate pre-support spectra can have negative raw coordinates.
                working=conditioned.copy();working[m.raw]=np.log1p(working[m.raw]/m.raw_scale)
                q=((working-m.center)/m.scale)[ix];cond=u+np.einsum('ij,j->i',adjustment,q-u[ix],optimize=False)
                condition_error=max(condition_error,float(np.max(abs(m.inverse(cond[None,:])[0]-conditioned))))
                repaired=np.clip(cond,m.low,m.high);repaired[ix]=np.minimum(repaired[ix],cap);expectedfinal=m.inverse(repaired[None,:])[0];expectedfinal[ix[unknown]]=0.
                repair_error=max(repair_error,float(np.max(abs(expectedfinal-native))))
                gradient=np.einsum('ij,j->i',precision,q-u[ix],optimize=False);pg=np.max(abs(q-np.minimum(q-gradient,cap)))
                if not row.solver_success:solver_rows.append(dict(candidate_id=row.candidate_id,selected=bool(row.selected),pareto=bool(row.pareto),status=row.solver_status,projected_gradient_inf=float(pg),upper_violation_max=float(np.maximum(q-cap,0).max()),global_optimality_certified=False))
            observed_checks=[]
            for j,f in enumerate(DEFECTS):
                source=original[0,ix[j]];output=native[ix[j]]
                if meta.loc[f,'stored_scale']=='log10':source=10.**source;output=10.**output
                known=np.isfinite(source);passed=bool(np.isfinite(output) and output<=source+1e-9) if known else None
                if known:observed_checks.append(passed)
                dr=dict(candidate_id=row.candidate_id,feature=f,source=source,output=output,delta=output-source,source_observed=bool(known),concentration_nonincrease=passed)
                for convention in ['mean','median']:
                    threshold=meta.loc[f,'threshold_'+convention];dr['threshold_'+convention]=threshold
                    dr['source_excess_'+convention]=max(source-threshold,0.) if known and np.isfinite(threshold) else np.nan
                    dr['output_excess_'+convention]=max(output-threshold,0.) if np.isfinite(output) and np.isfinite(threshold) else np.nan
                expecteddef.append(dr)
            finite=np.isfinite(native).all();ff=bool(all(observed_checks) and (finite or ci==0));allobj.append(obj);feasible.append(ff)
            duplicate=next((j for j,prev in enumerate(native_rows) if np.allclose(prev,native,rtol=0,atol=1e-10,equal_nan=True)),np.nan)
            native_rows.append(native);local.append(dict(candidate_id=row.candidate_id,candidate_index=ci,alpha=row.alpha,rho=row.rho,dT=obj[0],dChange=obj[1],dID=obj[2],feasible=ff,finite_native=bool(finite),duplicate_of=duplicate,observed_nonincrease=bool(all(observed_checks)),observed_defect_n=len(observed_checks),unknown_defect_n=int(unknown.sum()),fully_observed_certificate=bool(not unknown.any())))
        vals=np.asarray(allobj);eligible=np.flatnonzero(feasible)
        for i,r in enumerate(local):
            dominates=(vals[eligible]<=vals[i]+1e-10).all(1)&(vals[eligible]<vals[i]-1e-10).any(1)
            r['pareto']=bool(feasible[i] and not dominates.any())
        for budget in [.25,.5,1.]:
            good=[r for r in local if r['feasible'] and r['finite_native'] and r['dChange']<=budget and r['dID']<=budget and r['dT']<local[0]['dT']-1e-12]
            chosen=min(good,key=lambda r:(r['dT'],r['dChange'],r['dID'],r['alpha'],r['rho']))['candidate_index'] if good else 0
            rr=local[chosen];budgetrows.append(dict(split=split,source_beer=beer,budget=budget,candidate_index=chosen,dT=rr['dT'],dChange=rr['dChange'],dID=rr['dID'],fallback=chosen==0))
            if budget==.5:
                for r in local:r['selected']=r['candidate_index']==chosen
                selectedrows.append(dict(split=split,source_beer=beer,candidate_index=chosen))
        eb=evaluators[split];clf=classifiers[split];z_b=eb.transform(np.asarray(native_rows));pred,prob=numeric.classifier(clf,z_b);ti=list(clf.classes_).index('Tripel')
        for i,r in enumerate(local):r.update(B_prediction=str(pred[i]),B_target_probability=prob[i,ti],B_target_distance=np.linalg.norm(z_b[i]-eb.means['Tripel'])/np.sqrt(231))
        expectedcand.extend(local)
    ec=pd.DataFrame(expectedcand);c.table('all_candidate_objectives_Pareto_duplicates_selection_B_scores',cand,ec,['candidate_id'],['dT','dChange','dID','feasible','finite_native','duplicate_of','pareto','selected','B_prediction','B_target_probability','B_target_distance','observed_nonincrease','observed_defect_n','unknown_defect_n','fully_observed_certificate'])
    c.table('all_original_unit_defect_threshold_NA_records',defects,pd.DataFrame(expecteddef),['candidate_id','feature'],['source','output','delta','source_observed','threshold_mean','threshold_median','source_excess_mean','output_excess_mean','source_excess_median','output_excess_median'])
    c.table('all132_fixed_budget_decisions',pd.read_csv(base/'migration_budget_sensitivity.csv'),pd.DataFrame(budgetrows),['split','source_beer','budget'],['candidate_index','dT','dChange','dID','fallback'])
    c.table('all44_selected_representatives',pd.read_csv(base/'migration_selected.csv'),pd.DataFrame(selectedrows),['split','source_beer'],['candidate_index'])
    c.check('all_observed_native_chemical_constraints',all(r['concentration_nonincrease'] for r in expecteddef if r['source_observed']))
    c.check('all_observed_exported_certificates_true',defects.loc[defects.source_observed,'concentration_nonincrease'].eq(True).all())
    c.check('unobserved_source_certificates_stay_null',defects.loc[~defects.source_observed,'concentration_nonincrease'].isna().all())
    c.check('unknown_positive_transfer_is_zero_assumption',defects.loc[(~defects.source_observed)&(defects.candidate_index>0),'output'].eq(0).all())
    c.check('missing_MeSH_nonenal_thresholds_stay_null',defects.loc[defects.feature.isin(['MeSH','X.E..2.nonenal']),['threshold_mean','threshold_median']].isna().all().all())
    c.check('all_unprojected_grid_spectra_recomputed',unprojected_error<1e-9,dict(max_abs_error=unprojected_error))
    c.check('all_conditional_adjustments_recomputed',condition_error<1e-9,dict(max_abs_error=condition_error))
    c.check('all_support_repairs_and_zero_assumptions_recomputed',repair_error<1e-9,dict(max_abs_error=repair_error))
    c.check('all_numeric_multiplication_paths_three_backends',all(r['all_close'] for r in numeric.routes.values()),numeric.routes)
    c.check('LedoitWolf_shrinkage_and_covariance_explicit',numeric.cov_error<1e-9 and numeric.shrink_error<1e-9,dict(max_cov_error=numeric.cov_error,max_shrinkage_error=numeric.shrink_error))
    c.check('all180_ridge_SVD_coefficients_vs_independent_dual',numeric.ridge_coef_error<1e-9,dict(max_abs_error=numeric.ridge_coef_error))
    c.check('all_ridge_prediction_products_vs_explicit',numeric.ridge_prediction_error<1e-9,dict(max_abs_error=numeric.ridge_prediction_error))
    log=json.loads((base/'failure_log.json').read_text());c.check('solver_failure_ids_not_hidden',set(r['candidate_id'] for r in solver_rows)==set(r['candidate_id'] for r in log['solver_or_constraint_events']))
    dump('q3_numeric_products.json',dict(routes=numeric.routes,covariance_error=numeric.cov_error,shrinkage_error=numeric.shrink_error,ridge_coefficient_error=numeric.ridge_coef_error,ridge_prediction_error=numeric.ridge_prediction_error))
    dump('q3_solver_events.json',solver_rows)
    from audit_q3_summaries import run as check_summaries
    check_summaries(c,cand,ec,profiles,raw,features)
    means=expectedsplit.groupby('config')[['primary_matched_ED','primary_matched_baseline']].mean()
    c.numbers.update(n_eval_generated=79200,n_final_generated=6000,n_migration_candidates=2816,n_source_occurrences=44,max_objective_abs_error=objectives_error,all_ten_matched_ED_worse_than_real_baseline=bool((means.primary_matched_ED>means.primary_matched_baseline).all()),main_matched_ED=float(means.loc['main','primary_matched_ED']),real_matched_ED=float(means.loc['main','primary_matched_baseline']),solver_failure_events=solver_rows,independent_numeric_routes=numeric.routes)
