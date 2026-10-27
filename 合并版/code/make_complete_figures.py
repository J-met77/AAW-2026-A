#!/usr/bin/env python3
"""Render completed v3 outputs; no predictive/selection fits.

The preregistered .7-cutoff all-X coexpression graph is reconstructed solely as
an outcome-free descriptive delivery, never as out-of-fold efficacy evidence.
"""
import argparse
import json
from pathlib import Path
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from retrain_common import BASE,sha256,save_json


def tex(value):
    return str(value).replace('\\',r'\textbackslash{}').replace('_',r'\_\allowbreak{}').replace('&',r'\&').replace('%',r'\%').replace('#',r'\#').replace('.',r'.\allowbreak{}')


def resolved_locations(root=None,paper=None):
    return (Path(root or BASE/'results/unified_v3').resolve(),
            Path(paper or BASE/'paper_v3').resolve())


def generate(root=None,paper=None):
    root,paper=resolved_locations(root,paper)
    manifest=json.loads((root/'run_manifest.json').read_text())
    if manifest['status']!='completed':raise ValueError('No figures from incomplete science')
    figdir=paper/'figures';figdir.mkdir(parents=True,exist_ok=True)
    tables=paper/'tables';tables.mkdir(parents=True,exist_ok=True)
    plt.rcParams.update({'font.family':'DejaVu Sans','font.size':9,'axes.spines.top':False,
                         'axes.spines.right':False,'savefig.bbox':'tight','pdf.fonttype':42})
    blue,orange,gray='#235789','#E58936','#7A8B99'
    generated=[]
    def save(fig,name):
        fig.tight_layout(pad=1.2)
        for ext in ('pdf','png'):
            path=figdir/(name+'.'+ext)
            options={'metadata':{'CreationDate':None,'ModDate':None}} if ext=='pdf' else {}
            fig.savefig(path,dpi=170,**options);generated.append(path)
        plt.close(fig)
    q1=json.loads((root/'q1/summary.json').read_text());metrics=q1['primary_macro_nrmse']
    names=list(metrics);values=[metrics[n] for n in names]
    fig,ax=plt.subplots(figsize=(8,4))
    ax.barh(names,values,color=[orange if n=='Selector' else gray if n in ('Mean','StyleMean') else blue for n in names])
    ax.invert_yaxis();ax.set(xlabel='Outer-fold macro NRMSE (lower is better)',title='Q1: all prespecified candidates, not post-hoc selection')
    ax.axvline(metrics['JointET_leaf3'],color=gray,ls='--',lw=1)
    save(fig,'q1_compare')
    selective=pd.read_csv(root/'q1/selective_metrics.csv')
    sm=selective.groupby(['model','population'])[['nrmse','coverage','acceptance_rate']].mean()
    fig,axes=plt.subplots(1,2,figsize=(8,3.5))
    for k,model in enumerate(('Selector','ProperSelector')):
        v=[sm.loc[(model,g),'nrmse'] for g in ('all','accepted')]
        axes[0].bar(np.arange(2)+(k-.5)*.3,v,width=.3,label=model,color=[blue,orange][k])
    axes[0].set_xticks([0,1],['All held-out','Accepted only']);axes[0].set(ylabel='Macro NRMSE',title='Selective error is not overall improvement');axes[0].legend(fontsize=7)
    ood=pd.read_csv(root/'q1/ood.csv');interval=pd.read_csv(root/'q1/intervals.csv.gz')
    axes[1].bar(['Accepted fraction','Marginal coverage'],[ood.accepted.mean(),interval.covered.mean()],color=[blue,orange])
    axes[1].axhline(.9,color=gray,ls='--');axes[1].set(ylim=(0,1.05),title='Proper-X diagnostic / marginal interval')
    save(fig,'q1_ood')
    top=pd.read_csv(root/'q2/top3.csv');q2=json.loads((root/'q2/summary.json').read_text())
    # Explicit coexpression deliverable: outcome-free descriptive all-X graph at
    # the already declared .7 cutoff, not an out-of-fold efficacy statistic.
    from retrain_common import load_dataset
    from retrain_q2 import rankz
    from scipy.linalg.blas import dgemm
    data=load_dataset()
    ranks=rankz(data['x'].loc[:,data['molecules']].to_numpy(float))
    correlation=np.clip(dgemm(1.,ranks,ranks,trans_a=True)/len(ranks),-1.,1.)
    links=np.abs(correlation)>=.7;np.fill_diagonal(links,False)
    groups=pd.read_csv(root/'q2/full_groups.csv',float_precision='round_trip')
    groups['degree_at_abs_spearman_0_7']=links.sum(axis=1)
    groups['evidence_scope']='descriptive_all_X_not_outer_validation'
    groups.to_csv(tables/'q2_network_nodes.csv',index=False)
    edges=[{'source':data['molecules'][i],'target':data['molecules'][j],
            'rank_correlation':float(correlation[i,j]),'scope':'descriptive_all_X'}
           for i in range(len(ranks.T)) for j in range(i+1,len(ranks.T)) if links[i,j]]
    pd.DataFrame(edges,columns=['source','target','rank_correlation','scope']).to_csv(tables/'q2_network_edges.csv',index=False,float_format='%.17g')
    order=groups.sort_values(['group','feature_index'],kind='stable').feature_index.to_numpy(int)
    generated.extend([tables/'q2_network_nodes.csv',tables/'q2_network_edges.csv'])
    fig,axes=plt.subplots(1,3,figsize=(11,3.5))
    axes[0].scatter(top.style_stratified_consensus_frequency,-np.log10(np.maximum(top.bh_q,1e-300)),s=13,alpha=.6,color=blue)
    axes[0].axvline(.5,color=gray,ls='--');axes[0].axhline(-np.log10(.05),color=orange,ls='--')
    axes[0].set(xlabel='Stratified bootstrap Top3 frequency',ylabel='-log10 BH q (family = all 10850)',title='150 delivered factors; no causal claim')
    n=list(q2['mean_outer_nrmse']);v=[q2['mean_outer_nrmse'][k] for k in n]
    axes[1].barh(n,v,color=[gray if k=='StyleMean' else blue for k in n]);axes[1].set(xlabel='Outer macro NRMSE',title='Training-only robust numeric ablation')
    image=axes[2].imshow(correlation[np.ix_(order,order)],cmap='RdBu_r',vmin=-1,vmax=1,interpolation='nearest')
    axes[2].set(title='Descriptive molecular coexpression',xlabel='217 fields, complete-link group order',ylabel='217 molecular fields')
    fig.colorbar(image,ax=axes[2],fraction=.046,pad=.04)
    fig.tight_layout()
    save(fig,'q2_evidence')
    rates=pd.read_csv(root/'q3/style_split_rates.csv')
    ordered=['c_real_positive','copy_memory','near_copy_memory','column_independent','mean_diagonal_noise']
    avg=rates.groupby('kind')[['coverage','acceptance_known']].mean().reindex(ordered)
    fig,ax=plt.subplots(figsize=(8,3.6));xx=np.arange(len(ordered))
    ax.bar(xx-.18,avg.coverage,width=.35,label='Known coverage',color=gray)
    ax.bar(xx+.18,avg.acceptance_known,width=.35,label='Acceptance among known',color=blue)
    ax.set_xticks(xx,['Real C','Exact copy','Near copy','Independent columns','Diagonal noise'],rotation=12)
    ax.set(ylim=(0,1.05),ylabel='Unweighted style x split mean',title='Q3: positive, memory and negative controls; unknown retained')
    ax.legend(fontsize=8);save(fig,'q3_gate')
    distribution=pd.read_csv(root/'q3/distribution_metrics.csv')
    configs=['shared_residual_bootstrap','factor_shrink_rank8','per_style_copula_shrink','real']
    selected=distribution[distribution.config.isin(configs)]
    summary=selected.groupby('config')[['energy_distance','spearman_mae']].mean().reindex(configs)
    fig,axes=plt.subplots(1,2,figsize=(8,3.6),sharey=True)
    labels=['Residual bootstrap','Pooled factor','Shrunk copula','Real B reference']
    for ax,col,title in zip(axes,['energy_distance','spearman_mae'],['Matched energy distance','Spearman MAE (n >= 3)']):
        ax.barh(labels,summary[col],color=[blue,blue,blue,gray]);ax.set(title=title,xlabel='Style x split mean; lower is better')
    axes[1].tick_params(axis='y',labelleft=False)
    save(fig,'q3_distribution')
    choices=pd.read_csv(root/'migration/choices.csv');checks=pd.read_csv(root/'migration/candidate_checks.csv.gz')
    fig,axes=plt.subplots(2,1,figsize=(8,5.5))
    for k,context in enumerate(('holdout_C','deployment_description')):
        part=choices[choices.context==context];count=len(part)
        axes[0].bar(k,int(part.fallback.sum()),color=gray,label='Exact fallback' if k==0 else None)
        axes[0].bar(k,int((~part.fallback).sum()),bottom=int(part.fallback.sum()),color=blue,label='Nonzero proxy-feasible' if k==0 else None)
        axes[0].text(k,count+.1,str(count),ha='center')
    axes[0].set_ylim(0,max(1,choices.groupby('context').size().max())*1.18)
    axes[0].set_xticks([0,1],['C-role cases','All-source descriptive']);axes[0].set(title='Risk-constrained transfer: fallback is not success',ylabel='Cases (not independent)');axes[0].legend(fontsize=7)
    nonzero=checks[(checks.context=='deployment_description')&(checks.alpha>0)]
    rejected=[(~nonzero.all_chemical_nonincrease_verified).sum(),(~nonzero.all_predicted_risk_margins_nonpositive).sum(),(nonzero.gate!='accept').sum(),nonzero.ood.sum()]
    axes[1].barh(['Chemical unknown/increase','Uncertainty margin','Gate reject/unknown','OOD'],rejected,color=orange)
    axes[1].set(title='Overlapping failure reasons, fixed candidate budget',xlabel='Descriptive nonzero candidates')
    save(fig,'migration')
    lines=[r'\begin{longtable}{p{0.18\textwidth}p{0.32\textwidth}rr}',r'\caption{完整50维150项候选；频率为分层bootstrap consensus，q为全10850对BH。}\\',r'\toprule 属性 & 分子字段 & 频率 & BH $q$ \\\midrule\endfirsthead',r'\toprule 属性 & 分子字段 & 频率 & BH $q$ \\\midrule\endhead']
    for row in top.itertuples():
        lines.append('%s & %s & %.3f & %.4g \\\\'%(tex(row.target),tex(row.feature),row.style_stratified_consensus_frequency,row.bh_q))
    lines.extend([r'\bottomrule',r'\end{longtable}'])
    (tables/'q2_full.tex').write_text('\n'.join(lines)+'\n',encoding='utf-8')
    generated.append(tables/'q2_full.tex')
    receipt={'status':'pass','source_sha256':sha256(__file__),'training_manifest_sha256':sha256(root/'run_manifest.json'),
             'fit_models':False,'files':[{'path':str(f.relative_to(BASE)),'sha256':sha256(f)} for f in generated],
             'main_figure_count':6,'inferential_ci_from_generated_rows':False}
    save_json(paper/'figure_table_manifest.json',receipt)
    return receipt


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--results',type=Path);parser.add_argument('--paper',type=Path)
    a=parser.parse_args();generate(a.results,a.paper)
