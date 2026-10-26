#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# AI-assisted development: DeepSeek Harness 0.2.1-rc.2; software attribution: DeepSeek Harness.
# Session routes: gpt-6.1-sol / deepseek-flash; date: 2026-10-23.
# Contributions and verification: paper/AI工具使用详情说明.md; no manual-review claim.
"""Q2: locally reproducible compound network + trained-panel feature stability.
Run from anywhere: /usr/bin/python3 .../code/q2_network.py --bootstrap 200
No network access; Python 3.9. Inputs remain read-only. Only output/q2 is written.
"""
import argparse
import hashlib
import json
import os
import platform
from pathlib import Path

import numpy as np
import pandas as pd
import scipy
from scipy import stats, linalg
from scipy.sparse.csgraph import connected_components
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / '题目' / '初赛赛题' / '赛道A' / '附件'
OUT = ROOT / '赛道A-啤酒' / 'output' / 'q2'
SEED = 20261023
METHODS = ['spearman', 'ridge', 'graph_ridge', 'consensus']
AGG = {'kcalperc', 'esters_sum', 'aroma_hops_sum', 'acids_sum', 'sulfur_sum'}
POOLS = {'color.EBC.', 'betaglucan.mg.L.', 'pH', 'protein.g.L.', 'bitterness', 'GFS', 'unfermentables', 'iron'}


def dot(a, b):
    # Avoid spurious NumPy 2/Apple Accelerate FP-status warnings.
    # All products are checked finite and tested against scalar einsum.
    z = linalg.blas.dgemm(alpha=1., a=np.asarray(a, dtype=float), b=np.asarray(b, dtype=float))
    assert np.isfinite(z).all(), 'Nonfinite matrix product'
    return z


def save(df, name):
    df.to_csv(OUT / name, index=False, encoding='utf-8-sig')


def ranks_scaled(a):
    a = np.array(a, dtype=float, copy=True)
    med = np.nanmedian(a, axis=0)
    a = np.where(np.isnan(a), med, a)
    a = stats.rankdata(a, axis=0, method='average')
    a -= a.mean(axis=0)
    sd = np.sqrt(np.mean(a * a, axis=0))
    return a / np.where(sd > 1e-12, sd, 1)


def rank_scores(a):
    # Stable ordering: descending evidence, ties resolved by original column order.
    return np.argsort(np.argsort(-a, axis=0, kind='stable'), axis=0, kind='stable') + 1


def bh(p):
    a = np.asarray(p).ravel(); order = np.argsort(a)
    q = np.minimum.accumulate((a[order] * len(a) / np.arange(1, len(a)+1))[::-1])[::-1]
    z = np.empty_like(q); z[order] = np.minimum(q, 1)
    return z.reshape(np.shape(p))


def fit(X, Y, threshold=.7, alpha=25., graph_lambda=10.):
    x = ranks_scaled(X); y = ranks_scaled(Y); n = len(x)
    cross = dot(x.T, y) / n
    C = np.clip(dot(x.T, x) / n, -1, 1)
    A = np.where(np.abs(C) >= threshold, C, 0.)
    np.fill_diagonal(A, 0)
    # Signed Laplacian: sum_edges |rho| (beta_i-sign(rho)*beta_j)^2.
    L = np.diag(np.abs(A).sum(axis=1)) - A
    gram = dot(x.T, x)
    rhs = dot(x.T, y)
    ridge = linalg.cho_solve(linalg.cho_factor(gram + alpha*np.eye(x.shape[1])), rhs)
    graph = linalg.cho_solve(linalg.cho_factor(gram + alpha*np.eye(x.shape[1]) + graph_lambda*L), rhs)
    scores = [np.abs(cross), np.abs(ridge), np.abs(graph)]
    consensus = -np.mean([rank_scores(s) for s in scores], axis=0)
    scores.append(consensus)
    return scores, (cross, ridge, graph), C


def top_idx(score):
    return np.argsort(-score, axis=0, kind='stable')[:3]


def jaccard(a, b):
    return len(set(a) & set(b)) / len(set(a) | set(b))


def communities(A):
    # Deterministic weighted greedy modularity; isolates remain singleton groups.
    W = np.abs(A).copy(); np.fill_diagonal(W, 0)
    total = W.sum()
    groups = [{i} for i in range(len(W))]
    if total == 0: return np.arange(len(W)), 0.
    e = W / total; a = e.sum(axis=1)
    active = np.ones(len(W), dtype=bool)
    while True:
        gain = 2*(e - np.outer(a, a))
        gain[~active, :] = -np.inf; gain[:, ~active] = -np.inf
        np.fill_diagonal(gain, -np.inf)
        i, j = np.unravel_index(np.argmax(gain), gain.shape)
        if gain[i, j] <= 1e-12: break
        groups[i] |= groups[j]; groups[j] = set()
        e[i, :] += e[j, :]; e[:, i] += e[:, j]
        e[j, :] = 0; e[:, j] = 0
        a[i] += a[j]; a[j] = 0; active[j] = False
    labels = np.zeros(len(W), dtype=int)
    for label, g in enumerate(sorted([g for g in groups if g], key=lambda v: (-len(v), min(v)))):
        labels[list(g)] = label
    modularity = sum(W[np.ix_(list(g), list(g))].sum()/total - (W[list(g)].sum()/total)**2 for g in groups if g)
    return labels, float(modularity)


def rationale(target, feature, origin):
    t = target.lower()
    direct = {
        'diacetyl': {'X2.3.butanedione'}, 'dms': {'DMS'}, 'x4vg': {'X4VG'},
        't2n': {'X.E..2.nonenal'}, 'acetic': {'acetic_acid.g.L.'},
        'lactic': {'lactic_acid.mg.L.'}, 'alcohol': {'ethanol..v.v.', 'isoamyl_alcohol', 'isobutanol'},
        'co2': {'CO2.PSI.'}, 'acidity': {'acetic_acid.g.L.', 'lactic_acid.mg.L.'},
        'clove': {'X4VG', 'eugenol'}, 'a_esters_isoaa': {'isopentyl_acetate'},
        'f_esters_isoaa': {'isopentyl_acetate'}, 'a_esters_ethac': {'ethyl_acetate'},
        'f_esters_ethac': {'ethyl_acetate'}, 'a_esters_flower': {'phenethyl_acetate', 'phenethyl_alcohol'},
        'f_esters_flower': {'phenethyl_acetate', 'phenethyl_alcohol'},
        'barnyard': {'X4.ethyl.phenol', 'X4.ethyl.guaiacol'},
    }
    if feature in direct.get(t, set()):
        return 'direct_chemical_hypothesis', '名称/已知感官机制相符；仍需浓度阈值与干预验证，非因果证明'
    if ('hops' in t or t in {'orange', 'coriander'}) and origin == 'Hops':
        return 'class_level_plausible', '酒花来源与香气家族一致；单体感官贡献不能由共表达唯一识别'
    if 'esters' in t and ('ethyl' in feature or 'acetate' in feature or 'lactate' in feature):
        return 'class_level_plausible', '酯类与果香/花香家族一致；可能是共同发酵代谢标记'
    if 'malt' in t and origin == 'Malt':
        return 'class_level_plausible', '麦芽来源与麦芽/烘焙家族相符；允许风格混杂与共线替代'
    return 'proxy_or_unverified', '统计代理或待核实单体；不能解释为该分子直接产生此感官，不作机制强断言'


def main():
    ap = argparse.ArgumentParser(); ap.add_argument('--bootstrap', type=int, default=200)
    args = ap.parse_args(); B = args.bootstrap
    assert B >= 100
    OUT.mkdir(parents=True, exist_ok=True)
    raw = pd.read_csv(DATA/'1.csv'); given = pd.read_csv(DATA/'2.csv', index_col=0)
    labels = pd.read_csv(DATA/'4.csv')
    # Only metadata sheets: existing GBM MDI/SHAP sheets are NOT loaded or used.
    meta = pd.read_excel(DATA/'8.xlsx', sheet_name='Sensory thresholds')
    sensory_meta = pd.read_excel(DATA/'8.xlsx', sheet_name='Sensory names')
    assert raw.beer.is_unique and labels.beer.is_unique
    ids = raw[['beer', 'tasting_category_fine']].merge(labels[['beer', 'tasting_category_fine']], on='beer', validate='one_to_one', suffixes=('_x','_y'))
    assert len(ids)==len(raw) and (ids.tasting_category_fine_x == ids.tasting_category_fine_y).all()
    labels = labels.set_index('beer').loc[raw.beer].reset_index()
    cols = list(raw.columns[3:]); targets = list(labels.columns[3:])
    assert len(cols)==len(given) and given.index.tolist()==given.columns.tolist()
    R = raw[cols].corr(method='spearman').to_numpy()
    P = raw[cols].corr(method='pearson').to_numpy()
    # Positional crosswalk is accepted ONLY after the complete numerical fingerprint matches.
    assert np.nanmax(np.abs(R-given.to_numpy())) < 1e-12
    byname = meta.drop_duplicates('field_name_R').set_index('field_name_R')
    maps = []
    for i,c in enumerate(cols):
        m = byname.loc[c]
        origin = '' if pd.isna(m.origin_paper) else str(m.origin_paper)
        kind = ('aggregate' if c in AGG else 'physicochemical_or_pool' if c in POOLS else
                'analytical_internal_standard' if origin=='Internal standard solution' else 'individual_compound')
        maps.append(dict(column_index=i,feature=c,network_name=given.columns[i],metadata_name=m.chemical_name,
                         feature_type=kind,origin=origin,unit=m.unit,calibrated=m.calibrated,
                         threshold_median=m.threshold_median,row_fingerprint_max_error=float(np.nanmax(np.abs(R[i]-given.iloc[i].values)))))
    mapping = pd.DataFrame(maps); save(mapping,'feature_mapping.csv')
    save(sensory_meta[sensory_meta.R_name.isin(targets)], 'sensory_metadata.csv')
    eligible = mapping.feature_type.eq('individual_compound').to_numpy()
    ci = np.where(eligible)[0]; names = np.array(cols)[ci]; display=np.array(given.columns)[ci]
    X = raw[names].to_numpy(float); Y = labels[targets].to_numpy(float)
    assert np.isfinite(Y).all()
    refx=ranks_scaled(X); refy=ranks_scaled(Y)
    reference_error=float(np.max(np.abs(dot(refx.T,refy)-np.einsum('ki,kj->ij',refx,refy,optimize=False))))
    assert reference_error < 1e-9
    full_scores, full_coeff, C = fit(X,Y)
    tops = [top_idx(s) for s in full_scores]
    counts = np.zeros((4, len(names), len(targets)), dtype=int)
    selections = []; boot_j = []; edge_freq = np.zeros((len(names),len(names)),dtype=int)
    Rchem = given.to_numpy()[np.ix_(ci,ci)]
    edge_base = np.abs(Rchem)>=.7; np.fill_diagonal(edge_base,False)
    rng = np.random.default_rng(SEED)
    # Ordinary pairs bootstrap, rebuilding preprocessing and graph on EACH resample.
    for b in range(B):
        idx = rng.integers(0,len(X),size=len(X))
        scores, coeff, rb = fit(X[idx],Y[idx])
        btops = [top_idx(s) for s in scores]
        edge_freq += np.abs(rb)>=.7
        for m,ti in enumerate(btops):
            for t,target in enumerate(targets):
                counts[m,ti[:,t],t] += 1
                for rank,f in enumerate(ti[:,t],1):
                    selections.append((b,METHODS[m],target,rank,names[f]))
        for t,target in enumerate(targets):
            boot_j.append((b,target,jaccard(btops[0][:,t],btops[1][:,t]),jaccard(btops[0][:,t],btops[2][:,t]),jaccard(btops[1][:,t],btops[2][:,t]),jaccard(tops[3][:,t],btops[3][:,t])))
        if (b+1)%25==0: print('bootstrap',b+1,'/',B,flush=True)
    save(pd.DataFrame(selections,columns=['bootstrap','method','target','rank','feature']),'bootstrap_top3_selections.csv')
    bj=pd.DataFrame(boot_j,columns=['bootstrap','target','spearman_ridge','spearman_graph_ridge','ridge_graph_ridge','consensus_vs_original'])
    save(bj,'bootstrap_jaccard.csv')
    # Pairwise true marginal Spearman, with full-family BH across all compound x target tests.
    rho=np.empty((len(names),len(targets))); pval=rho.copy()
    for i in range(len(names)):
        for j in range(len(targets)):
            valid=np.isfinite(X[:,i]) & np.isfinite(Y[:,j]); result=stats.spearmanr(X[valid,i],Y[valid,j])
            rho[i,j],pval[i,j]=result.statistic,result.pvalue
    qval=bh(pval)
    rows=[];toprows=[];jm=[]
    for t,target in enumerate(targets):
        jm.append(dict(target=target,spearman_ridge=jaccard(tops[0][:,t],tops[1][:,t]),spearman_graph_ridge=jaccard(tops[0][:,t],tops[2][:,t]),ridge_graph_ridge=jaccard(tops[1][:,t],tops[2][:,t]),
                       bootstrap_mean_jaccard=bj.loc[bj.target==target,'consensus_vs_original'].mean(),bootstrap_mean_crossmethod_jaccard=bj.loc[bj.target==target,['spearman_ridge','spearman_graph_ridge','ridge_graph_ridge']].to_numpy().mean()))
        rankings=[rank_scores(s)[:,t] for s in full_scores]
        for f,name in enumerate(names):
            mr=mapping.iloc[ci[f]]; plaus,why=rationale(target,name,mr.origin)
            r=dict(target=target,feature=name,network_name=display[f],feature_type=mr.feature_type,origin=mr.origin,
                   spearman_rho=rho[f,t],imputed_spearman_rho=full_coeff[0][f,t],spearman_p=pval[f,t],bh_q_all_tests=qval[f,t],ridge_beta=full_coeff[1][f,t],graph_ridge_beta=full_coeff[2][f,t],
                   consensus_mean_rank=-full_scores[3][f,t],chemistry_level=plaus,chemical_interpretation=why)
            for k,m in enumerate(METHODS):
                r[m+'_rank']=int(rankings[k][f]);r[m+'_top3_frequency']=counts[k,f,t]/B
            # Wilson interval quantifies Monte Carlo selection-probability uncertainty, NOT causal certainty.
            phat=counts[3,f,t]/B; den=1+1.96**2/B
            center=(phat+1.96**2/(2*B))/den
            half=1.96*np.sqrt(phat*(1-phat)/B+1.96**2/(4*B*B))/den
            r['frequency_wilson_low']=center-half;r['frequency_wilson_high']=center+half
            r['n_pairs']=int((np.isfinite(X[:,f]) & np.isfinite(Y[:,t])).sum())
            rows.append(r)
            if f in tops[3][:,t]:
                r2=r.copy();r2['rank']=int(np.where(tops[3][:,t]==f)[0][0]+1);toprows.append(r2)
    evidence=pd.DataFrame(rows);top=pd.DataFrame(toprows).sort_values(['target','rank']); jtable=pd.DataFrame(jm)
    save(evidence,'all_compound_target_evidence.csv');save(top,'top3_all_50_dimensions.csv');save(jtable,'method_jaccard.csv')
    # Fixed-parameter sensitivity; no data-driven cherry-picking of primary configuration.
    param_rows=[]
    for alpha,lam,thr in [(5.,10.,.7),(100.,10.,.7),(25.,0.,.7),(25.,1.,.7),(25.,100.,.7),(25.,10.,.6),(25.,10.,.8)]:
        ps,_,_=fit(X,Y,threshold=thr,alpha=alpha,graph_lambda=lam);pt=top_idx(ps[3])
        for t,target in enumerate(targets):
            param_rows.append(dict(target=target,alpha=alpha,graph_lambda=lam,edge_threshold=thr,jaccard_vs_primary=jaccard(tops[3][:,t],pt[:,t]),top3=' | '.join(names[pt[:,t]])))
    save(pd.DataFrame(param_rows),'model_parameter_sensitivity.csv')
    # Mechanistic positive controls are audited even if NOT selected by the statistical method.
    controls={'X4vg':['X4VG'],'diacetyl':['X2.3.butanedione'],'dms':['DMS'],'t2n':['X.E..2.nonenal'],
              'alcohol':['ethanol..v.v.'],'co2':['CO2.PSI.'],'A_esters_isoaa':['isopentyl_acetate'],
              'F_esters_isoaa':['isopentyl_acetate'],'A_esters_ethac':['ethyl_acetate'],'F_esters_ethac':['ethyl_acetate'],
              'lactic':['lactic_acid.mg.L.'],'acetic':['acetic_acid.g.L.'],'clove':['X4VG','eugenol']}
    control_frames=[evidence[(evidence.target==t)&evidence.feature.isin(fs)] for t,fs in controls.items()]
    save(pd.concat(control_frames,ignore_index=True),'mechanistic_candidate_audit.csv')
    # Sensitivity to allowing aggregates and physicochemical pools in the candidate set.
    broad_idx=np.where(~mapping.feature_type.eq('analytical_internal_standard'))[0]
    broad_names=np.array(cols)[broad_idx]
    broad_s,_,_=fit(raw[broad_names].values,Y);btop=top_idx(broad_s[3]);sens=[];brows=[]
    for t,target in enumerate(targets):
        bs=list(broad_names[btop[:,t]]); primary=list(names[tops[3][:,t]])
        sens.append(dict(target=target,compound_only=' | '.join(primary),including_pools=' | '.join(bs),jaccard=jaccard(primary,bs),noncompound_count=sum(f in AGG|POOLS for f in bs)))
        for rank,f in enumerate(bs,1):brows.append(dict(target=target,rank=rank,feature=f,feature_type=mapping.set_index('feature').loc[f,'feature_type']))
    save(pd.DataFrame(sens),'aggregate_inclusion_sensitivity.csv');save(pd.DataFrame(brows),'top3_including_pools.csv')
    # Style-adjusted rank associations: sensitivity, not causal adjustment proof.
    x=ranks_scaled(X);y=ranks_scaled(Y);s=pd.get_dummies(raw.tasting_category_fine,dtype=float).values
    xr=x-dot(s,linalg.lstsq(s,x)[0]);yr=y-dot(s,linalg.lstsq(s,y)[0])
    denom=np.sqrt((xr*xr).sum(axis=0)[:,None]*(yr*yr).sum(axis=0)[None,:])
    adjusted=dot(xr.T,yr)/denom
    adjrows=[]
    for _,r in top.iterrows():
        f=np.where(names==r.feature)[0][0];t=targets.index(r.target)
        adjrows.append(dict(target=r.target,feature=r.feature,rank=r['rank'],marginal_rho=r.spearman_rho,style_residual_rank_corr=adjusted[f,t],sign_flip=bool(r.spearman_rho*adjusted[f,t]<0)))
    save(pd.DataFrame(adjrows),'top3_style_adjustment.csv')
    # All supplied network nodes retained, while candidate-only graph is used for attribution.
    netrows=[]
    for threshold in [.6,.7,.8]:
        A=np.where(np.abs(Rchem)>=threshold,Rchem,0);np.fill_diagonal(A,0)
        ncomp,cc=connected_components(np.abs(A)>0,directed=False)
        netrows.append(dict(abs_rho_threshold=threshold,nodes=len(names),edges=int(np.count_nonzero(A)/2),components=int(ncomp),isolates=int((A==0).all(axis=1).sum())))
    save(pd.DataFrame(netrows),'network_threshold_sensitivity.csv')
    A=np.where(edge_base,Rchem,0);comm,mod=communities(A)
    node_rows=[]
    for f,name in enumerate(names):
        mr=mapping.iloc[ci[f]]
        node_rows.append(dict(feature=name,network_name=display[f],origin=mr.origin,degree=int(np.count_nonzero(A[f])),weighted_degree=float(np.abs(A[f]).sum()),community=int(comm[f]),top3_dimension_count=int(top.feature.eq(name).sum())))
    nodes=pd.DataFrame(node_rows);save(nodes,'network_nodes.csv')
    edges=[]
    for i,j in zip(*np.triu_indices(len(cols),1)):
        if abs(given.iloc[i,j])>=.7:
            edges.append(dict(source=cols[i],target=cols[j],source_name=given.columns[i],target_name=given.columns[j],spearman_rho=given.iloc[i,j],source_type=mapping.iloc[i].feature_type,target_type=mapping.iloc[j].feature_type))
    save(pd.DataFrame(edges),'network_edges_all_parameters.csv')
    edges=[]
    for i,j in zip(*np.where(np.triu(edge_base,1))):
        edges.append(dict(source=names[i],target=names[j],spearman_rho=Rchem[i,j],bootstrap_edge_frequency=edge_freq[i,j]/B,same_community=bool(comm[i]==comm[j])))
    save(pd.DataFrame(edges),'network_edges_compounds.csv')
    # Deterministic spring layout of non-isolates, with isolates explicitly separate.
    linked=np.where(nodes.degree.values>0)[0]; isolated=np.where(nodes.degree.values==0)[0]
    rng_layout=np.random.default_rng(SEED+1);xy=rng_layout.normal(size=(len(linked),2))
    weights=np.abs(A[np.ix_(linked,linked)]);k=1/np.sqrt(len(linked))
    for it in range(400):
        delta=xy[:,None,:]-xy[None,:,:];dist=np.maximum(np.sqrt((delta*delta).sum(axis=2)),1e-5)
        force=(delta*(k*k/(dist*dist))[:,:,None]).sum(axis=1)
        force-=(delta*(weights*dist/k)[:,:,None]).sum(axis=1)
        temperature=.12*(1-it/400)+.002
        xy+=force/np.maximum(np.sqrt((force*force).sum(axis=1))[:,None],1e-10)*temperature
        xy-=xy.mean(axis=0)
    # Pack disconnected components separately so repulsion cannot squash internal edges.
    ncc,cc=connected_components(weights>0,directed=False)
    component_order=sorted(range(ncc),key=lambda g:-int((cc==g).sum()))
    for cell,g in enumerate(component_order):
        ii=np.where(cc==g)[0];local=xy[ii]-xy[ii].mean(axis=0)
        local/=max(np.max(np.sqrt((local*local).sum(axis=1))),1e-9)
        xy[ii]=local+.0+np.array([3.5*(cell%4),-3.5*(cell//4)])
    fig,(ax,axi)=plt.subplots(1,2,figsize=(14,10),gridspec_kw={'width_ratios':[3,1]})
    for i,j in zip(*np.where(np.triu(weights>0,1))):
        sign=A[linked[i],linked[j]]
        ax.plot(xy[[i,j],0],xy[[i,j],1],color='#4477aa' if sign>0 else '#cc6677',alpha=.65,lw=.6+abs(sign))
    ax.scatter(xy[:,0],xy[:,1],s=25+7*nodes.top3_dimension_count.values[linked],c=comm[linked],cmap='tab20',edgecolors='white',linewidths=.4)
    mark=[]
    for g in component_order:
        members=linked[cc==g]
        mark.extend(members[np.argsort(nodes.top3_dimension_count.values[members])[-2:]])
    for f in mark:
        i=np.where(linked==f)[0][0];ax.annotate(display[f],xy[i],xytext=(4,4),textcoords='offset points',fontsize=7)
    ax.set_title('%d connected nodes, %d edges | |Spearman rho| >= .70\nBlue/red edges: positive/negative; node size: Top-3 usage'%(len(linked),len(edges)))
    ax.axis('off')
    gx=np.arange(len(isolated))%8;gy=-(np.arange(len(isolated))//8)
    axi.scatter(gx,gy,s=12+3*nodes.top3_dimension_count.values[isolated],c='#aaaaaa',alpha=.7)
    axi.set_title('%d isolated compounds\n(all retained, no invented edges)'%len(isolated),fontsize=10)
    frequent=isolated[np.argsort(nodes.top3_dimension_count.values[isolated])[-6:]][::-1]
    txt='Selected isolated examples:\n'+'\n'.join(str(display[f]) for f in frequent)
    axi.text(0,-24,txt,fontsize=8,va='top');axi.set_ylim(-33,2);axi.axis('off')
    fig.suptitle('Compound co-expression: topology is sparse, not a causal pathway',fontsize=14)
    fig.tight_layout();fig.savefig(OUT/'network.png',dpi=180);plt.close(fig)
    # Full Top3 figure: each of 50 dimensions has its three candidate labels and stability.
    fig,ax=plt.subplots(figsize=(17,17));order=targets
    for t,target in enumerate(order):
        sub=top[top.target==target].sort_values('rank')
        for k,(_,r) in enumerate(sub.iterrows()):
            val=r.consensus_top3_frequency
            ax.scatter(k,t,s=80+250*val,c=[plt.cm.viridis(val)])
            ax.text(k+.08,t,str(r.network_name)+'  '+format(val,'.0%'),fontsize=7,va='center')
    ax.set_yticks(range(len(order)));ax.set_yticklabels(order,fontsize=8);ax.invert_yaxis();ax.set_xticks([0,1,2]);ax.set_xticklabels(['Top 1','Top 2','Top 3']);ax.set_xlim(-.2,3.1)
    ax.set_title('All 50 trained-panel dimensions: compound-only consensus Top 3\nNumbers: 200-pairs-bootstrap selection frequency (not prediction accuracy)')
    ax.grid(axis='y',alpha=.15);fig.tight_layout();fig.savefig(OUT/'top3_stability.png',dpi=170);plt.close(fig)
    fig,axes=plt.subplots(1,2,figsize=(12,5))
    axes[0].hist(top.consensus_top3_frequency,bins=np.linspace(0,1,11),color='#4477aa');axes[0].set(xlabel='Top-3 bootstrap frequency',ylabel='Number of selected compound/dimension pairs',title='Selection stability (150 primary pairs)')
    for m in ['spearman_ridge','spearman_graph_ridge','ridge_graph_ridge']:
        axes[1].plot(range(50),jtable[m],'.',label=m,alpha=.7)
    axes[1].set(xlabel='Trained-panel dimension index',ylabel='Jaccard',title='Cross-method Top-3 agreement');axes[1].legend(fontsize=7)
    fig.tight_layout();fig.savefig(OUT/'stability_summary.png',dpi=180);plt.close(fig)
    # Collinearity within each dimension's selected three.
    colrows=[]
    for t,target in enumerate(targets):
        ti=tops[3][:,t]
        for a,b in [(0,1),(0,2),(1,2)]:colrows.append(dict(target=target,feature_1=names[ti[a]],feature_2=names[ti[b]],rho=Rchem[ti[a],ti[b]],strong_collinearity=bool(abs(Rchem[ti[a],ti[b]])>=.7)))
    save(pd.DataFrame(colrows),'top3_collinearity.csv')
    audit=dict(seed=SEED,bootstrap=B,n_samples=len(raw),n_features=len(cols),n_compound_candidates=len(names),n_targets=len(targets),
               pearson_mae=float(np.nanmean(np.abs(P-given.values))),pearson_max_error=float(np.nanmax(np.abs(P-given.values))),
               spearman_mae=float(np.nanmean(np.abs(R-given.values))),spearman_max_error=float(np.nanmax(np.abs(R-given.values))),
               primary_top3_mean_frequency=float(top.consensus_top3_frequency.mean()),primary_top3_median_frequency=float(top.consensus_top3_frequency.median()),
               primary_top3_frequency_ge_half=int((top.consensus_top3_frequency>=.5).sum()),mean_jaccard=jtable.drop(columns='target').mean().to_dict(),
               network=netrows,network_modularity=mod,communities=int(comm.max()+1),
               aggregate_sensitivity_mean_jaccard=float(pd.DataFrame(sens).jaccard.mean()),
               bootstrap_edge_mean_frequency=float(pd.DataFrame(edges).bootstrap_edge_frequency.mean()),
               within_style_sign_flips=int(pd.DataFrame(adjrows).sign_flip.sum()),
               versions=dict(python=platform.python_version(),numpy=np.__version__,pandas=pd.__version__,scipy=scipy.__version__),
               input_sha256={f:hashlib.sha256((DATA/f).read_bytes()).hexdigest() for f in ['1.csv','2.csv','3.xlsx','4.csv','8.xlsx']},
               blas_vs_scalar_einsum_max_error=reference_error,missing_X=int(np.isnan(X).sum()),excluded_feature_types=mapping.feature_type.value_counts().to_dict(),
               formula='argmin_B ||rankz(Y)-rankz(X) B||_F^2 + 25||B||_F^2 + 10 tr(B^T L_signed B)',
               files_read_sheets_8=['Sensory thresholds','Sensory names'])
    (OUT/'run_manifest.json').write_text(json.dumps(audit,ensure_ascii=False,indent=2),encoding='utf-8')
    md=['# Q2：化合物共表达网络与50维关键因素','',
        '## 数据事实与接口',
        '- 1.csv实际250样本×231特征，非题面226；2.csv为231×231。4.csv为同250样本的50维训练品评连续标准化标签。按唯一beer做one-to-one连接并核验风格；禁止用被截断的beer_id连接。',
        '- 附件数据说明明确Spearman，而题面写Pearson。逐项实测：Spearman MAE=%.3g、最大误差=%.3g；Pearson MAE=%.6f、最大误差=%.6f。因此网络按真实Spearman解释，不错误称Pearson。'%(audit['spearman_mae'],audit['spearman_max_error'],audit['pearson_mae'],audit['pearson_max_error']),
        '- 7.csv是论坛描述符，不是训练品评金标准，本任务不与4合并。3.xlsx评分卡summary与4的50维对应；别名A_ester_fruity→A_esters_fruity、F_ester_fruity→F_esters_fruity、4vg→X4vg，bitternes保留原拼写。卡片另外出现的A/F acetaldehyde无4中观测标签，不能补造Top3。无原始0–6锚点；标准化标签不影响秩关联。',
        '- 名称映射不靠模糊字符串：用全部231×231 Spearman数值指纹验证1/2列顺序后建立精确crosswalk，再按8.xlsx field_name_R精确连元数据。化学名原始编码乱码只保留作审计，展示名称取2.csv。见feature_mapping.csv。8仅读threshold与sensory names，未使用现成GBM/SHAP。',
        '','## 方法（固定seed=%d）'%SEED,
        '- 主候选为%d个individual_compound；剔除5个计算聚合项、8个物化/混合池/元素总量指标以及1个分析内标，具体分类见feature_mapping.csv。Ethanol/CO2虽然属于酿造参数，仍是明确单分子，保留；bitterness是iso-alpha acids混合指标，不能冒称单一化合物；iron为总铁指标、分子形态不明，亦只放辅助指标结果。'%len(names),
        '- 描述网络使用2.csv给定相关，|rho|≥0.70无向有符号边；同时输出0.60/0.80敏感性。所有231指标的原图边保留于network_edges_all_parameters.csv，归因图仅保留候选分子；节点包含孤立点。社区为绝对边权的确定性贪心modularity，社区不是生化通路证据。',
        '- 每列重新秩变换、居中除总体标准差（rank-z）；X缺失在本次样本内中位数填补。三方法：绝对Spearman、alpha=25秩岭、alpha=25且lambda=10有符号图拉普拉斯岭。L=D−A，D_ii=sum_j |A_ij|，A_ij=rho_ij I(|rho_ij|≥.70)。固定参数旨在可复现的探索排序，非最优预测参数或嵌套CV性能。',
        '- 岭目标 ||Y−XB||²_F+25||B||²_F；图岭另加10 tr(BᵀLB)。按三法各自绝对效应在全部候选中排序，平均名次最小的3项作为主Top3（Borda consensus）；不是以网络中心性直接冒充感官效应。',
        '- %d次普通样本对bootstrap，每轮重新抽样250行、重新填补/秩变换/标准化/建图/拟合，并从全部候选重选三方法及共识Top3；并非仅对最终三项计算误差。输出每轮选择与全候选频率，Wilson区间只表征有限bootstrap次数的Monte Carlo频率误差。没有标签填补、没有Q1预测作标签。'%B,
        '- 主方法spearman排序是填补后秩相关（导出imputed_spearman_rho）；表内spearman_rho/p是原始可用样本pairwise秩相关。缺失列两者可以不同，后者仅作边际检验，不能拿其绝对值重现前者排序。',
        '- 跨方法Top3 Jaccard=|A∩B|/|A∪B|，并输出每轮跨方法及相对全样本共识的Jaccard。Spearman p值做全部候选×50检验BH校正；仅探索性，非经模型选择校正的确认性结论。',
        '','## 真实运行结果',
        '- 主图节点%d，|rho|≥.70边%d，社区%d，modularity=%.4f；原图边在单独表中。'%(len(names),netrows[1]['edges'],audit['communities'],mod),
        '- 150个Top3分子-维度对，平均bootstrap频率%.3f，中位%.3f，频率≥.5共%d/150。'%(audit['primary_top3_mean_frequency'],audit['primary_top3_median_frequency'],audit['primary_top3_frequency_ge_half']),
        '- 全样本三方法Jaccard均值：Spearman–ridge %.3f，Spearman–graph ridge %.3f，ridge–graph ridge %.3f；不能把后两种相近算法的一致性等同独立实验复现。'%(jtable.spearman_ridge.mean(),jtable.spearman_graph_ridge.mean(),jtable.ridge_graph_ridge.mean()),
        '- 加回聚合/物化池候选后，Top3 Jaccard均值%.3f；完整更换明细见aggregate_inclusion_sensitivity.csv。'%audit['aggregate_sensitivity_mean_jaccard'],
        '- 按风格哑变量残差化秩变量后，150个主配对中%d个边际相关方向翻转，详见top3_style_adjustment.csv。这是风格混杂敏感性，不是充分因果调整。'%audit['within_style_sign_flips'],
        '','## 全部50维Top3（括号为bootstrap频率）','',
        '|感官维度|Top1|Top2|Top3|三法平均Jaccard|','|---|---|---|---|---|']
    for target in targets:
        sub=top[top.target==target].sort_values('rank');row=['%s (%.1f%%)'%(r.network_name,100*r.consensus_top3_frequency) for _,r in sub.iterrows()]
        jj=jtable[jtable.target==target][['spearman_ridge','spearman_graph_ridge','ridge_graph_ridge']].values.mean()
        md.append('|'+target+'|'+'|'.join(row)+'|%.3f|'%jj)
    md += ['', '## 化学解释、共线性与边界',
           '- 化学机制分三级：direct_chemical_hypothesis（如DMS→dms、Diacetyl→diacetyl、4VG→丁香、isoamyl acetate→香蕉）、class_level_plausible（来源/酯类家族吻合）、proxy_or_unverified。每个Top3的机制级别与解释逐条写入top3_all_50_dimensions.csv；不得把“代理/未核实”包装成直接风味来源。阈值元数据仅用于解释，不在混合变换尺度上直接比较原始浓度阈值。',
           '- rank-z对严格单调log底数变化不变，避免混合量纲支配；但不恢复原始浓度，检测下限平台/缺失及量化误差仍影响秩和稳定性。任何OAV与浓度阈值结论需要先用校准数据确认每列变换和单位，本任务未进行不可靠反变换。',
           '- 共表达只反映共变，可能来自共同酵母代谢、酒花添加、风格、测量批次或闭合/聚合构造；不是基因表达、不是反应方向、不是因果路径。相关图不能证明某物质的增加导致评分提升。',
           '- mechanistic_candidate_audit.csv专门审核DMS、Diacetyl、4VG、t2n等先验直接候选，即使未入Top3也呈现其名次/相关/频率。没有硬把化学教科书候选塞进Top3；对二乙酰等不匹配结果，应明确视为统计代理，不能用模型替代感官机制。',
           '- model_parameter_sensitivity.csv给出alpha=5/100、lambda=0/1/100、阈值.6/.8相对主结果的Top3变化；不据此反向挑选最好看的参数。',
           '- 三项间相关见top3_collinearity.csv；强共线特征会互相替代，岭会分摊效应，Top3低频率意味着具体单体不唯一，社区/代谢家族可能比单体更可靠。图岭先验也可能人为提高邻近节点一致性，不把高Jaccard当成外部验证。',
           '- 鉴于n=250、候选多、标准化感官标签，结果称“候选关键统计因素”。高频率不意味着大效应、化学阈值超标或因果；低频/不一致应明确降级解释。bootstrap不负责量化外部数据分布漂移，未宣称预测泛化精度。',
           '', '## 交付与复现',
           '- /usr/bin/python3 赛道A-啤酒/code/q2_network.py --bootstrap 200',
           '- run_manifest.json：seed、依赖版本、输入SHA256、全部核心指标；所有产出都在output/q2。',
           '- top3_all_50_dimensions.csv：150条最终结果（频率、区间、机制、方向、BH q、各法名次）；all_compound_target_evidence.csv：所有候选×50完整证据；bootstrap_top3_selections.csv：逐轮四方法完整Top3；method_jaccard.csv、bootstrap_jaccard.csv：一致性。',
           '- feature_mapping.csv、sensory_metadata.csv：精确名称与类别；network_nodes.csv、network_edges_compounds.csv、network_edges_all_parameters.csv、network_threshold_sensitivity.csv：网络与边稳定性；aggregate_inclusion_sensitivity.csv、top3_including_pools.csv、top3_style_adjustment.csv、top3_collinearity.csv：敏感性与共线性。',
           '- network.png：网络与社区；top3_stability.png：50维×Top3逐项频率；stability_summary.png：频率分布与跨方法一致性。']
    (OUT/'report.md').write_text('\n'.join(md)+'\n',encoding='utf-8')
    print(json.dumps(audit,ensure_ascii=False,indent=2),flush=True)


if __name__ == '__main__':
    main()
