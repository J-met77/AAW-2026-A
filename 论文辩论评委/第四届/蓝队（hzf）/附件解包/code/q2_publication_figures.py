#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# AI-assisted development: DeepSeek Harness 0.2.1-rc.2; software attribution: DeepSeek Harness.
# Session routes: gpt-6.1-sol / deepseek-flash; date: 2026-10-23.
# Contributions and verification: paper/AI工具使用详情说明.md; no manual-review claim.
"""Publication figures ONLY: read frozen Q2 tables, never refit/rewrite results.
/usr/bin/python3 赛道A-啤酒/code/q2_publication_figures.py
Final physical width 6.6 inches, all text >=9 pt. PNG/PDF/SVG share layout.
"""
import hashlib
import json
from pathlib import Path
import numpy as np
import pandas as pd
from scipy.sparse.csgraph import connected_components
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

OUT=Path(__file__).resolve().parents[1]/'output'/'q2'
INPUTS=['network_nodes.csv','network_edges_compounds.csv','top3_all_50_dimensions.csv','method_jaccard.csv','run_manifest.json']
plt.rcParams.update({'font.family':'DejaVu Sans','font.size':9,'axes.labelsize':9,
                     'axes.titlesize':10,'xtick.labelsize':9,'ytick.labelsize':9,
                     'legend.fontsize':9,'pdf.fonttype':42,'ps.fonttype':42,
                     'svg.fonttype':'none','axes.spines.top':False,'axes.spines.right':False})


def write_formats(fig,stem):
    for text in fig.findobj(matplotlib.text.Text):
        assert text.get_fontsize()>=9, (text.get_text(),text.get_fontsize())
    assert fig.get_size_inches()[0]==6.6
    for suffix in ['png','pdf','svg']:
        fig.savefig(OUT/(stem+'.'+suffix),dpi=320,facecolor='white')
    plt.close(fig)


def network(nodes,edges,manifest):
    names=list(nodes.feature);lookup={n:i for i,n in enumerate(names)}
    A=np.zeros((len(names),len(names)))
    for _,r in edges.iterrows():
        i=lookup[r.source];j=lookup[r.target];A[i,j]=A[j,i]=r.spearman_rho
    linked=np.where(np.any(A!=0,axis=1))[0]
    n_isolates=len(names)-len(linked)
    W=np.abs(A[np.ix_(linked,linked)])
    ncc,cc=connected_components(W>0,directed=False)
    order=sorted(range(ncc),key=lambda g:(-int((cc==g).sum()),int(np.where(cc==g)[0][0])))
    pos=np.zeros((len(linked),2));rng=np.random.default_rng(int(manifest['seed'])+12)
    # Local layout of each actual connected component, then compact 4x4 packing.
    for cell,g in enumerate(order):
        ii=np.where(cc==g)[0];m=len(ii);xy=rng.normal(size=(m,2));w=W[np.ix_(ii,ii)]
        for it in range(160):
            delta=xy[:,None,:]-xy[None,:,:]
            dist=np.maximum(np.sqrt((delta*delta).sum(axis=2)),1e-5)
            force=(delta/(dist*dist)[:,:,None]).sum(axis=1)
            force-=(delta*(w*dist)[:,:,None]).sum(axis=1)
            xy+=force/np.maximum(np.sqrt((force*force).sum(axis=1))[:,None],1e-10)*(.08*(1-it/160)+.003)
            xy-=xy.mean(axis=0)
        xy/=max(np.max(np.abs(xy)),1e-9)
        xy[:,0]*=.40;xy[:,1]*=.32
        pos[ii]=xy+np.array([1.12*(cell%4),-1.0*(cell//4)])
    fig=plt.figure(figsize=(6.6,4.25))
    ax=fig.add_axes([.025,.235,.95,.59])
    for i,j in zip(*np.where(np.triu(W>0,1))):
        color='#4477AA' if A[linked[i],linked[j]]>0 else '#CC6677'
        ax.plot(pos[[i,j],0],pos[[i,j],1],color=color,lw=.8,alpha=.75,zorder=1)
    # Communities from the frozen inference output; layout does not infer new groups.
    ax.scatter(pos[:,0],pos[:,1],s=12+2*nodes.iloc[linked].top3_dimension_count.to_numpy(),
               c=nodes.iloc[linked].community,cmap='tab20',edgecolors='white',linewidths=.35,zorder=2)
    key=['ethanol..v.v.','isobutanol','isopentyl_acetate','ethyl_octanoate','X2.undecanol','neryl.propanoate']
    legend=['Ethanol','Isobutanol','Isoamyl acetate','Ethyl octanoate','2-undecanol','Neryl propanoate']
    for number,name in enumerate(key,1):
        ix=np.where(linked==lookup[name])[0][0]
        # White numbered annotation, offset in physical points, not tiny compound names.
        offset=(7,7) if number!=4 else (-8,-9)
        ax.annotate(str(number),pos[ix],xytext=offset,textcoords='offset points',fontsize=9,
                    ha='center',va='center',bbox=dict(boxstyle='circle,pad=.12',fc='white',ec='#333333',lw=.6),
                    arrowprops=dict(arrowstyle='-',color='#555555',lw=.5),zorder=4)
    ax.set_xlim(-.57,3.98);ax.set_ylim(-3.5,.5);ax.axis('off')
    fig.text(.5,.965,'Compound co-expression network',ha='center',fontsize=11,weight='bold')
    fig.text(.5,.905,'%d connected nodes; %d edges; |Spearman rho| >= 0.70'%(len(linked),len(edges)),ha='center',fontsize=9)
    fig.text(.5,.855,'%d isolated compounds retained in tables, omitted from layout'%n_isolates,ha='center',fontsize=9,color='#444444')
    for i,label in enumerate(legend):
        fig.text(.075+.49*(i//3),.182-.040*(i%3),'%d  %s'%(i+1,label),fontsize=9)
    fig.text(.5,.025,'Color: community; size: Top-3 usage; blue/red: positive/negative edge.',ha='center',fontsize=9)
    write_formats(fig,'network_publication')


def stability(top,jaccard,manifest):
    fig=plt.figure(figsize=(6.6,3.3))
    ax=fig.add_axes([.09,.29,.36,.53]);bx=fig.add_axes([.65,.29,.30,.53])
    freq=top.consensus_top3_frequency.to_numpy()
    ax.hist(freq,bins=np.linspace(0,1,11),color='#4477AA',edgecolor='white',linewidth=.6)
    ax.axvline(.5,color='#CC6677',lw=1.1,ls='--')
    ax.set_xlim(0,1);ax.set_xticks([0,.5,1]);ax.set_xlabel('Bootstrap selection frequency')
    ax.set_ylabel('Compound-dimension pairs')
    ax.set_title('(a) Top-3 stability',loc='left',fontsize=10)
    labels=['S - R','S - G','R - G']
    means=jaccard[['spearman_ridge','spearman_graph_ridge','ridge_graph_ridge']].mean().to_numpy()
    bars=bx.barh(np.arange(3),means,color=['#BBBBBB','#88CCEE','#228833'],height=.56)
    bx.set_yticks(np.arange(3));bx.set_yticklabels(labels);bx.invert_yaxis()
    bx.set_xlim(0,1);bx.set_xticks([0,.5,1]);bx.set_xlabel('Mean Top-3 Jaccard')
    bx.set_title('(b) Method agreement',loc='left',fontsize=10)
    for bar,value in zip(bars,means):
        bx.text(value+.025,bar.get_y()+bar.get_height()/2,'%.3f'%value,va='center',fontsize=9)
    fig.text(.5,.95,'%d bootstrap resamples; %d/150 selected pairs have frequency >= 0.50'%(manifest['bootstrap'],int((freq>=.5).sum())),ha='center',fontsize=9)
    fig.text(.5,.105,'S: Spearman; R: ridge; G: graph ridge. Agreement is not causal evidence.',ha='center',fontsize=9)
    fig.text(.5,.035,'Related ridge methods are not independent replications.',ha='center',fontsize=9,color='#555555')
    write_formats(fig,'stability_publication')


def main():
    hashes={f:hashlib.sha256((OUT/f).read_bytes()).hexdigest() for f in INPUTS}
    nodes=pd.read_csv(OUT/INPUTS[0]);edges=pd.read_csv(OUT/INPUTS[1]);top=pd.read_csv(OUT/INPUTS[2]);j=pd.read_csv(OUT/INPUTS[3])
    manifest=json.loads((OUT/INPUTS[4]).read_text())
    network(nodes,edges,manifest);stability(top,j,manifest)
    assert hashes=={f:hashlib.sha256((OUT/f).read_bytes()).hexdigest() for f in INPUTS}
    print('PASS: six publication graphics generated at width=6.6in; all text >=9pt; frozen tables unchanged.')


if __name__=='__main__':main()
