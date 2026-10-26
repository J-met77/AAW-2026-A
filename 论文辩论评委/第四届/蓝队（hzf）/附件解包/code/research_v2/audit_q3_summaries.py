#!/usr/bin/python3
"""Independent fixed same-C-source summaries and Q1 proxy replay (no reselection)."""
import numpy as np
import pandas as pd
import joblib
from audit_common import OUT,dump


def run(c,candidates,independent,profiles,raw,features):
    base=OUT/'q3'
    extra=candidates[['candidate_id','split','source_beer']]
    rows=independent.merge(extra,on='candidate_id',validate='one_to_one')
    points=[]
    for label,mask in [('source',rows.candidate_index==0),('legacy_alpha1_rho1',np.isclose(rows.alpha,1.)&np.isclose(rows.rho,1.)),('new_fixed_budget',rows.selected)]:
        f=rows[mask].copy();f['point']=label;points.append(f)
    points=pd.concat(points,ignore_index=True);by=[]
    for (split,point),g in points.groupby(['split','point']):
        by.append(dict(split=int(split),point=point,n_sources=len(g),B_target_recognition=float((g.B_prediction=='Tripel').mean()),B_target_probability=g.B_target_probability.mean(),B_target_distance=g.B_target_distance.mean(),A_target_distance=g.dT.mean(),dChange=g.dChange.mean(),dID=g.dID.mean(),n_fallback=int((g.candidate_index==0).sum()),n_unknown_sources=int((g.unknown_defect_n>0).sum())))
    by=pd.DataFrame(by);columns=['n_sources','B_target_recognition','B_target_probability','B_target_distance','A_target_distance','dChange','dID','n_fallback','n_unknown_sources']
    c.table('fixed_source_legacy_new_same_C_by_split',pd.read_csv(base/'migration_point_comparison_by_split.csv'),by,['split','point'],columns)
    summary=[];keys=['B_target_recognition','B_target_probability','B_target_distance','A_target_distance','dChange','dID']
    for point in ['source','legacy_alpha1_rho1','new_fixed_budget']:
        g=points[(points.split>=0)&(points.point==point)];ss=by[(by.split>=0)&(by.point==point)]
        c.check('same33_source_occurrences/'+point,len(g)==33 and g.source_beer.nunique()==11 and g.groupby('source_beer').size().eq(3).all())
        summary.append(dict(point=point,weighting='pooled33_C_source_occurrences',B_target_recognition=float((g.B_prediction=='Tripel').mean()),B_target_probability=g.B_target_probability.mean(),B_target_distance=g.B_target_distance.mean(),A_target_distance=g.dT.mean(),dChange=g.dChange.mean(),dID=g.dID.mean()))
        summary.append(dict(point=point,weighting='equal9_split_mean',**{k:float(ss[k].mean()) for k in keys}))
        full=by[(by.split==-1)&(by.point==point)].iloc[0]
        summary.append(dict(point=point,weighting='all250_fit_descriptive',**{k:full[k] for k in keys}))
    c.table('fixed_C_pooled33_equal9_and_full11_weighting',pd.read_csv(base/'migration_point_comparison_summary.csv'),pd.DataFrame(summary),['point','weighting'],keys)
    dump('q3_same_source_comparison.json',summary)
    b=joblib.load(OUT.parent/'q1/model.joblib');saved=np.load(base/'sensory_diagnostics.npz',allow_pickle=False)
    generated=np.load(base/'final_generated_profiles.npz',allow_pickle=False)['native']
    selected=candidates[(candidates.split==-1)&candidates.selected]
    native=profiles['repaired'][selected.index];source=raw.set_index('beer').loc[selected.source_beer,features].reset_index(drop=True)
    generated_prediction=b['model'].predict(pd.DataFrame(generated,columns=features)[b['features']]);source_prediction=b['model'].predict(source[b['features']]);transferred=b['model'].predict(pd.DataFrame(native,columns=features)[b['features']])
    for name,expected in [('generated',generated_prediction),('source',source_prediction),('transferred',transferred)]:c.equal('v1_Q1_proxy_replay_diagnostic_only/'+name,saved[name],expected)
    diagnostics=[]
    for i,beer in enumerate(selected.source_beer):
        for j,t in enumerate(b['targets']):diagnostics.append(dict(source_beer=int(beer),target=t,source_prediction=source_prediction[i,j],output_prediction=transferred[i,j],delta=transferred[i,j]-source_prediction[i,j]))
    c.table('all550_sensory_proxy_deltas_not_real_sensory',pd.read_csv(base/'sensory_transfer_diagnostics.csv'),pd.DataFrame(diagnostics),['source_beer','target'],['source_prediction','output_prediction','delta'])
    c.check('sensory_proxy_not_mislabelled_real',pd.read_csv(base/'sensory_transfer_diagnostics.csv').real_sensory_verified.eq(False).all())
    c.numbers['same_C_source_comparison']=summary
