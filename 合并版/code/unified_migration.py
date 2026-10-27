#!/usr/bin/env python3
"""Isolated-role exploratory migration, with abstention and exact fallback.

Predictive error margins are conservative heuristics, not joint guarantees on
synthetic counterfactuals. No held-out sensory labels select any candidate.
"""
from pathlib import Path
import numpy as np
import pandas as pd
from retrain_q1 import conformal_quantile
from retrain_q2 import fit_ranking
from unified_common import (load_dataset,load_protocol,prepare_output,save_json,save_csv,
                            build_generation_roles,RobustTransform,OODGuard,DEFAULT_OUTPUT)


def assess_candidate(source,candidate,source_prediction,prediction,q,chemical_indices,
                     sensory_indices,gate_decision,ood,change,target_improvement,fallback=False):
    source,candidate=np.asarray(source,float),np.asarray(candidate,float)
    if source.shape!=candidate.shape:raise ValueError('Mismatched chemical profiles')
    observed=np.isfinite(source[chemical_indices])
    chemically_known=bool(observed.all())
    chem_delta=candidate[chemical_indices]-source[chemical_indices]
    chemical_pass=bool(chemically_known and np.isfinite(chem_delta).all() and np.all(chem_delta<=1e-10))
    proxy_delta=np.asarray(prediction)[sensory_indices]-np.asarray(source_prediction)[sensory_indices]
    margin=2.*np.asarray(q)[sensory_indices]
    risk_upper=proxy_delta+margin
    risk_pass=bool(np.isfinite(risk_upper).all() and np.all(risk_upper<=1e-10))
    exact=bool(np.array_equal(source,candidate,equal_nan=True))
    if fallback and not exact:raise ValueError('Fallback must preserve source and missingness exactly')
    known_unknowns=int((~observed).sum())
    feasible=bool(not fallback and chemical_pass and risk_pass and gate_decision=='accept' and not ood
                  and np.isfinite(candidate).all() and change<=.5+1e-10 and target_improvement>1e-12)
    return {'feasible_nonzero':feasible,'fallback':bool(fallback),'exact_source_preserved':exact,
            'known_chemical_endpoints':int(observed.sum()),'unknown_chemical_endpoints':known_unknowns,
            'all_chemical_nonincrease_verified':chemical_pass,'chemical_status':'known' if chemically_known else 'unknown',
            'all_predicted_risk_margins_nonpositive':risk_pass,'max_risk_upper':float(np.max(risk_upper)),
            'gate':str(gate_decision),'ood':bool(ood),'normalized_change':float(change),
            'target_distance_improvement':float(target_improvement),'real_sensory_verified':False,
            'proxy_delta':proxy_delta.tolist(),'risk_margin':margin.tolist(),'risk_upper':risk_upper.tolist()}


def repair_nonincrease(source,candidate,indices):
    source,candidate=np.asarray(source,float),np.asarray(candidate,float).copy()
    for index in indices:
        candidate[index]=min(candidate[index],source[index]) if np.isfinite(source[index]) else np.nan
    return candidate


def run(data,protocol,out):
    from unified_q1 import fit_selected
    from unified_q3 import fit_gate
    out=prepare_output(out)
    spec=protocol['migration']
    styles=np.asarray(data['styles'])
    source_rows=np.flatnonzero(np.isin(styles,spec['source_styles']))
    target=spec['target_style']
    if not len(source_rows) or target not in set(styles):raise ValueError('Migration styles absent')
    x=data['x'].to_numpy(float)
    sensory=[data['targets'].index(t) for t in spec['protected_sensory']]
    chemicals=[data['features'].index(t) for t in spec['protected_chemical_fields']]
    molecule_indices=[data['features'].index(t) for t in data['molecules']]
    tables={name:[] for name in ['roles','inner_roles','candidate_checks','choices','calibration','q2_geometry_factors']}
    profiles,profile_ids,audits=[],[],[]
    for role in build_generation_roles(data,protocol)[:spec['splits']]:
        split=role['split']
        afit,acal=role['afit'],role['acal']
        for label in ('afit','acal','b','c'):
            tables['roles'].extend({'split':split,'role':label,'beer':int(data['beer'][i]),'row_index':int(i)} for i in role[label])
        if len(acal)<9:raise ValueError('Insufficient calibration for declared finite 90% quantile')
        model,selection=fit_selected(data,afit,protocol,{'context':'migration_afit','fold':split})
        tables['inner_roles'].extend(dict(row,split=split) for row in selection['roles'])
        pcal=model.predict(data['x'].iloc[acal],styles[acal])
        q=conformal_quantile(np.abs(data['y'][acal]-pcal),protocol['q1']['interval']['alpha'])
        for i,index in enumerate(acal):
            for j,name in enumerate(data['targets']):
                tables['calibration'].append({'split':split,'beer':int(data['beer'][index]),'target':name,
                    'observed':float(data['y'][index,j]),'predicted':float(pcal[i,j]),'q':float(q[j])})
        guard=OODGuard(protocol['q1']['ood']['training_quantile']).fit(data['x'].iloc[afit])
        gate=fit_gate(data['x'].iloc[afit],styles[afit],data['x'].iloc[acal],styles[acal],protocol)
        transform=RobustTransform('asinh').fit(data['x'].iloc[afit])
        # Geometry scale and target center use Afit only, not B/C target profiles.
        zfit=transform.transform(x[afit]);zfit=np.where(np.isfinite(zfit),zfit,0.)
        geometry_scale=np.where(zfit.std(axis=0)>1e-12,zfit.std(axis=0),1.)
        target_ix=styles[afit]==target
        if int(target_ix.sum())<2:raise ValueError('Target style lacks Afit support')
        target_z=np.median(zfit[target_ix],axis=0)
        ranking=fit_ranking(x[np.ix_(afit,molecule_indices)],data['y'][afit],styles[afit],protocol['q2']['ridge_alpha'])
        keys=np.unique(ranking['tops']['consensus'][:,sensory])
        weights=np.ones(len(data['features']))
        for j in keys:
            feature=data['molecules'][int(j)]
            weights[data['features'].index(feature)]=2.
            tables['q2_geometry_factors'].append({'split':split,'feature':feature,'weight':2.,'fit_role':'afit',
                'interpretation':'exploratory geometry weight; not causal or high-confidence factor'})
        def distance(z):return float(np.sqrt(np.average(((z-target_z)/geometry_scale)**2,weights=weights)))
        eval_rows=[i for i in source_rows if i in set(role['c'])]
        # Primary C-role evaluation; split 0 also provides a separate all-source
        # deployment description. Training-source rows are never relabeled C.
        work=[(int(i),'holdout_C') for i in eval_rows]
        if split==0:work.extend((int(i),'deployment_description') for i in source_rows)
        for index,context in work:
            source=x[index].copy();source_z=transform.transform(source[None,:])[0]
            source_z=np.where(np.isfinite(source_z),source_z,0.)
            base_distance=distance(source_z)
            base_prediction=model.predict(data['x'].iloc[[index]],styles[[index]])[0]
            candidates=[]
            for alpha in spec['alpha_grid']:
                fallback=alpha==0.
                if fallback:candidate=source.copy()
                else:
                    proposed=transform.inverse((source_z+alpha*(target_z-source_z))[None,:])[0]
                    candidate=repair_nonincrease(source,proposed,chemicals)
                cz=transform.transform(candidate[None,:])[0]
                cz=np.where(np.isfinite(cz),cz,0.)
                delta=float(np.sqrt(np.mean(((cz-source_z)/geometry_scale)**2)))
                target_distance=distance(cz)
                frame=pd.DataFrame([candidate],columns=data['features'])
                prediction=model.predict(frame,np.array([target]))[0]
                decision=str(gate.decide(frame,np.array([target]))[0])
                ood=bool(guard.is_ood(frame)[0])
                check=assess_candidate(source,candidate,base_prediction,prediction,q,chemicals,sensory,
                    decision,ood,delta,base_distance-target_distance,fallback)
                identity={'split':split,'context':context,'source_beer':int(data['beer'][index]),'source_style':str(styles[index]),
                          'target_style':target,'alpha':float(alpha),'source_role':'c' if index in set(role['c']) else 'non_c',
                          'selected_model':selection['selected'],'target_distance':target_distance}
                record=dict(identity,**{k:v for k,v in check.items() if k not in ('proxy_delta','risk_margin','risk_upper')})
                record['proxy_delta']=';'.join('%.17g'%v for v in check['proxy_delta'])
                record['risk_margin']=';'.join('%.17g'%v for v in check['risk_margin'])
                record['risk_upper']=';'.join('%.17g'%v for v in check['risk_upper'])
                tables['candidate_checks'].append(record)
                candidates.append((record,candidate))
            eligible=[p for p in candidates if p[0]['feasible_nonzero']]
            selected=min(eligible,key=lambda p:(p[0]['target_distance'],p[0]['normalized_change'],p[0]['alpha'])) if eligible else candidates[0]
            choice,profile=selected
            tables['choices'].append(dict(choice,selection_rule='fixed-budget risk-constrained target distance',
                nonzero_success_claimed=False,why_fallback='no nonzero feasible candidate' if choice['fallback'] else 'not fallback'))
            profiles.append(profile)
            profile_ids.append({k:choice[k] for k in ('split','context','source_beer','alpha','fallback')})
        audits.append({'split':split,'selected':selection['selected'],'selection_scores':selection['scores'],
                       'model':model.audit(),'guard':guard.audit(),'gate':gate.audit(),
                       'geometry_transform':transform.audit(),'q':q.tolist(),
                       'afit_beer':data['beer'][afit].tolist(),'acal_beer':data['beer'][acal].tolist()})
    for name,rows in tables.items():save_csv(out/(name+'.csv.gz' if name in ('candidate_checks','calibration','inner_roles') else name+'.csv'),rows)
    save_csv(out/'profile_index.csv',profile_ids)
    np.savez_compressed(out/'chosen_profiles.npz',native=np.asarray(profiles),features=np.asarray(data['features']))
    save_json(out/'fitting_audit.json',audits)
    choice=pd.DataFrame(tables['choices'])
    primary=choice[choice.context=='holdout_C']
    deploy=choice[choice.context=='deployment_description']
    summary={'scope':protocol['scope'],'source_styles':spec['source_styles'],'target_style':target,
             'primary_case_count':len(primary),'primary_nonzero':int((~primary.fallback).sum()),
             'primary_exact_fallbacks':int(primary.fallback.sum()),'deployment_cases':len(deploy),
             'deployment_nonzero':int((~deploy.fallback).sum()),'deployment_exact_fallbacks':int(deploy.fallback.sum()),
             'all_deployment_source_beers':deploy.source_beer.astype(int).tolist(),
             'candidate_budget_per_case':len(spec['alpha_grid']),'real_sensory_verified':False,
             'risk_margin_is_joint_90pct_guarantee':False,
             'unknown_source_endpoint_can_pass_nonzero':False,'fallback_counts_as_success':False,
             'selection_uses_c_response':False,'q2_geometry_ranking_uses_only_afit':True,
             'generation_outputs_are_recipes':False}
    save_json(out/'summary.json',summary)
    (out/'report.md').write_text('# 隔离角色下风险约束迁移\n\n'+
        '主要比较仅C角色Pils/Lager源样；Afit拟合预测/目标几何/分子排序，Acal仅校准误差与门。\n\n'+
        '冻结候选预算%d；主要非零%d/%d；描述性全源非零%d/%d。\n\n'%
        (summary['candidate_budget_per_case'],summary['primary_nonzero'],len(primary),summary['deployment_nonzero'],len(deploy))+
        '预测裕度是保守代理启发式，不是联合90%或真实感官安全保证；缺失不算通过、原样回退不算成功。\n',encoding='utf-8')
    return summary
