#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# AI-assisted development: DeepSeek Harness 0.2.1-rc.2; software attribution: DeepSeek Harness.
# Session routes: gpt-6.1-sol / deepseek-flash; date: 2026-10-23.
# Contributions and verification: paper/AI工具使用详情说明.md; no manual-review claim.
"""Read-only numerical/output validation. Writes only output/q2/validation.json."""
import importlib.util
import json
from pathlib import Path
import numpy as np
import pandas as pd
from scipy import linalg

HERE=Path(__file__).resolve().parent
spec=importlib.util.spec_from_file_location('q2_network',str(HERE/'q2_network.py'))
q=importlib.util.module_from_spec(spec);spec.loader.exec_module(q)

def main():
    out=q.OUT
    mapping=pd.read_csv(out/'feature_mapping.csv')
    top=pd.read_csv(out/'top3_all_50_dimensions.csv')
    evidence=pd.read_csv(out/'all_compound_target_evidence.csv')
    selection=pd.read_csv(out/'bootstrap_top3_selections.csv')
    manifest=json.loads((out/'run_manifest.json').read_text())
    B=manifest['bootstrap'];n=manifest['n_compound_candidates']
    assert len(top)==150 and top.target.nunique()==50
    assert top.groupby('target').size().eq(3).all()
    assert top.groupby('target')['rank'].apply(lambda a:set(a)=={1,2,3}).all()
    assert top.groupby('target').feature.nunique().eq(3).all()
    assert set(top.feature).issubset(set(mapping.loc[mapping.feature_type=='individual_compound','feature']))
    assert 'iron' not in set(top.feature)
    assert len(evidence)==n*50
    assert len(selection)==B*4*50*3
    assert selection.groupby(['bootstrap','method','target']).size().eq(3).all()
    assert selection.groupby(['bootstrap','method','target']).feature.nunique().eq(3).all()
    for method in q.METHODS:
        sel=selection[selection.method==method]
        freq=sel.groupby(['target','feature']).size().div(B)
        values=evidence.set_index(['target','feature'])[method+'_top3_frequency']
        expected=freq.reindex(values.index).fillna(0)
        assert np.max(np.abs(values-expected))<1e-12
        assert np.max(np.abs(values.groupby('target').sum()-3))<1e-12
    for field in ['spearman_rho','imputed_spearman_rho','spearman_p','bh_q_all_tests','ridge_beta','graph_ridge_beta','consensus_mean_rank']:
        assert np.isfinite(evidence[field]).all(),field
    assert evidence.bh_q_all_tests.between(0,1).all()
    assert top.consensus_top3_frequency.between(0,1).all()
    # Independently recover the consensus directly from the three exported base ranks.
    for target,g in evidence.groupby('target',sort=False):
        g=g.copy();g['mean_rank']=g[['spearman_rank','ridge_rank','graph_ridge_rank']].mean(axis=1)
        expected=list(g.sort_values('mean_rank',kind='stable').head(3).feature)
        actual=list(top[top.target==target].sort_values('rank').feature)
        assert expected==actual,(target,expected,actual)
    # Check actual re-execution for the original fit and first three bootstrap resamples.
    raw=pd.read_csv(q.DATA/'1.csv');y=pd.read_csv(q.DATA/'4.csv').set_index('beer').loc[raw.beer].reset_index()
    names=list(mapping.loc[mapping.feature_type=='individual_compound','feature']);targets=list(y.columns[3:])
    X=raw[names].values;Y=y[targets].values
    scores,coeff,C=q.fit(X,Y);tops=[q.top_idx(s) for s in scores]
    j=pd.read_csv(out/'method_jaccard.csv')
    for t,target in enumerate(targets):
        r=j[j.target==target].iloc[0]
        assert r.spearman_ridge==q.jaccard(tops[0][:,t],tops[1][:,t])
        assert r.spearman_graph_ridge==q.jaccard(tops[0][:,t],tops[2][:,t])
        assert r.ridge_graph_ridge==q.jaccard(tops[1][:,t],tops[2][:,t])
    rng=np.random.default_rng(q.SEED)
    for b in range(3):
        idx=rng.integers(0,len(X),size=len(X));bs,_,_=q.fit(X[idx],Y[idx])
        for m,method in enumerate(q.METHODS):
            ti=q.top_idx(bs[m])
            for t,target in enumerate(targets):
                actual=list(selection[(selection.bootstrap==b)&(selection.method==method)&(selection.target==target)].sort_values('rank').feature)
                assert actual==list(np.array(names)[ti[:,t]])
    # Cholesky estimates agree with an independently evaluated signed-Laplacian normal equation.
    x=q.ranks_scaled(X);yr=q.ranks_scaled(Y)
    A=np.where(np.abs(C)>=.7,C,0.);np.fill_diagonal(A,0)
    L=np.diag(np.abs(A).sum(axis=1))-A
    assert linalg.eigvalsh(L).min()>-1e-10
    rhs=np.einsum('ki,kj->ij',x,yr,optimize=False)
    gram=np.einsum('ki,kj->ij',x,x,optimize=False)
    residual=np.einsum('ij,jk->ik',gram+25*np.eye(n)+10*L,coeff[2],optimize=False)-rhs
    assert np.max(np.abs(residual))<1e-8
    edges=pd.read_csv(out/'network_edges_compounds.csv')
    assert len(edges)==97 and edges.bootstrap_edge_frequency.between(0,1).all()
    assert edges.spearman_rho.abs().ge(.7).all()
    report=dict(status='PASS',n_dimensions=50,top3_pairs=150,n_candidates=n,bootstrap=B,
                bootstrap_selection_rows=len(selection),evidence_rows=len(evidence),checked_replay_bootstraps=3,
                normal_equation_max_residual=float(np.max(np.abs(residual))),
                checks=['coverage','compound_only','all_bootstrap_frequencies_recounted','rank_consensus_recovered',
                        'full_sample_jaccards_recomputed','first_3_bootstraps_exactly_replayed','finite_effects',
                        'signed_laplacian_PSD','independent_normal_equation','network_edges'])
    (out/'validation.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
    print(json.dumps(report,ensure_ascii=False,indent=2))

if __name__=='__main__':main()
