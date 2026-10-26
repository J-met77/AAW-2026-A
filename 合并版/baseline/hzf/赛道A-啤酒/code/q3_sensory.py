# AI-assisted development: DeepSeek Harness 0.2.1-rc.2; software attribution: DeepSeek Harness.
# Session routes: gpt-6.1-sol / deepseek-flash; date: 2026-10-23.
# Contributions and verification: paper/AI工具使用详情说明.md; no manual-review claim.
"""Q3 sensory interface closure: standardized model predictions, never panel scores."""
from pathlib import Path
import json
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from q1_interface import predict_profiles

ROOT=Path(__file__).resolve().parents[2]
OUT=ROOT/'赛道A-啤酒/output/q3'
DATA=ROOT/'题目/初赛赛题/赛道A/附件'
plt.rcParams.update({'font.family':'DejaVu Sans','font.size':10,'pdf.fonttype':42,'svg.fonttype':'none'})


def save(fig,name):
    for ext in ['png','pdf','svg']:fig.savefig(OUT/(name+'.'+ext),dpi=300,bbox_inches='tight')
    plt.close(fig)


def main():
    d=pd.read_csv(DATA/'1.csv')
    g=pd.read_csv(OUT/'generated_profiles.csv')
    t=pd.read_csv(OUT/'transferred_profiles.csv')
    gp=predict_profiles(g)
    tp=predict_profiles(t)
    source=d.set_index('beer').loc[t.source_beer].reset_index()
    sp=predict_profiles(source)
    pd.concat([g[['sample_id','target_style']],gp],axis=1).to_csv(OUT/'generated_sensory_standardized.csv',index=False)
    pd.concat([t[['sample_id','target_style','source_beer']],tp],axis=1).to_csv(OUT/'transferred_sensory_standardized.csv',index=False)
    pd.concat([t[['source_beer']],sp],axis=1).to_csv(OUT/'source_sensory_standardized.csv',index=False)
    long=[]
    for s in ['Tripel','Kriek','Lambic']:
        pred=gp[g.target_style==s]
        for f in gp:
            long.append({'style':s,'sensory_dimension':f,'mean':pred[f].mean(),
                         'std':pred[f].std(),'q05':pred[f].quantile(.05),'q95':pred[f].quantile(.95)})
    summary=pd.DataFrame(long)
    summary.to_csv(OUT/'generated_sensory_summary.csv',index=False)
    selected=['A_malt_all','A_hops_all','A_esters_all','acidity','bitternes','sweetness',
              'X4vg','diacetyl','dms','stale_hops','t2n','lactic','acetic','barnyard','alcohol','body']
    means=summary.pivot(index='style',columns='sensory_dimension',values='mean').loc[['Tripel','Kriek','Lambic'],selected]
    fig,ax=plt.subplots(figsize=(11,3.8))
    limit=max(.5,abs(means.to_numpy()).max())
    im=ax.imshow(means.to_numpy(),cmap='RdBu_r',vmin=-limit,vmax=limit,aspect='auto')
    ax.set_xticks(range(len(selected)));ax.set_xticklabels(selected,rotation=45,ha='right')
    ax.set_yticks(range(3));ax.set_yticklabels(means.index)
    ax.set_title('Generated sensory fingerprints: model-predicted standardized scale (not 0–6)')
    fig.colorbar(im,ax=ax,label='Predicted centered panel value',shrink=.8)
    fig.tight_layout();save(fig,'sensory_fingerprints')
    changes=[]
    for f in sp:
        delta=tp[f].to_numpy()-sp[f].to_numpy()
        changes.append({'dimension':f,'source_mean':sp[f].mean(),'transfer_mean':tp[f].mean(),
                        'mean_delta':delta.mean(),'min_delta':delta.min(),'max_delta':delta.max(),
                        'predicted_nonincrease_n':int(sum(delta<=1e-9)), 'n_sources':len(delta)})
    changes=pd.DataFrame(changes)
    changes.to_csv(OUT/'transfer_sensory_changes.csv',index=False)
    fig,ax=plt.subplots(figsize=(9,4.2))
    picks=['A_esters_all','acidity','sweetness','alcohol','body','X4vg','diacetyl','dms','stale_hops','t2n']
    sub=changes.set_index('dimension').loc[picks]
    x=np.arange(len(picks));ax.bar(x-.18,sub.source_mean,.36,label='Source Pils/Lager',color='#d58600')
    ax.bar(x+.18,sub.transfer_mean,.36,label='Constrained Tripel transfer',color='#367ba5')
    ax.set_xticks(x);ax.set_xticklabels(picks,rotation=35,ha='right')
    ax.set(ylabel='Model-predicted centered panel value',title='Chemical constraints do not guarantee sensory-proxy monotonicity')
    ax.legend(frameon=False);fig.tight_layout();save(fig,'transfer_sensory')
    # Secondary, explicitly labelled surrogate-safe diagnostic. Main experiment untouched.
    from q3_model import ConditionalGaussian, DEFECTS
    audit=pd.read_csv(OUT/'scale_threshold_audit.csv')
    features=list(d.columns[3:])
    m=ConditionalGaussian(audit).fit(d[features],d.tasting_category_fine)
    median=d[features].median()
    selected_rows=[];selections=[]
    for i in range(len(t)):
        original=source.iloc[[i]][features].reset_index(drop=True)
        base=original.fillna(median)
        candidates=[]
        grid=np.linspace(0.,1.,21)
        for alpha in grid:
            if alpha==0:
                candidate=original.copy()
            else:
                candidate=base*(1-alpha)+t.iloc[[i]][features].reset_index(drop=True)*alpha
                for f in DEFECTS:
                    if original[f].isna().iloc[0]:candidate[f]=0.
            candidates.append(candidate)
        candidates=pd.concat(candidates,ignore_index=True)
        preds=predict_profiles(candidates)
        distance=np.linalg.norm(m.transform(candidates)-m.means['Tripel'],axis=1)/np.sqrt(len(features))
        feasible=preds.stale_hops.to_numpy()<=sp.stale_hops.iloc[i]+1e-9
        feasible[0]=True
        choice=int(np.argmin(np.where(feasible,distance,np.inf)))
        if distance[choice]>=distance[0]-1e-12:choice=0
        selected_rows.append(candidates.iloc[[choice]])
        selections.append(dict(source_beer=int(t.source_beer.iloc[i]),alpha=float(grid[choice]),
            fallback_to_source=bool(choice==0),source_target_distance=float(distance[0]),
            secondary_target_distance=float(distance[choice]),source_stale_hops=float(sp.stale_hops.iloc[i]),
            main_stale_hops=float(tp.stale_hops.iloc[i]),secondary_stale_hops=float(preds.stale_hops.iloc[choice]),
            secondary_stale_delta=float(preds.stale_hops.iloc[choice]-sp.stale_hops.iloc[i]),
            feasible_grid_points=int(feasible.sum())))
    secondary=pd.concat(selected_rows,ignore_index=True)
    secondary.insert(0,'source_beer',t.source_beer.to_numpy())
    secondary.to_csv(OUT/'secondary_surrogate_safe_transfers.csv',index=False)
    secondary_sens=predict_profiles(secondary)
    pd.concat([secondary[['source_beer']],secondary_sens],axis=1).to_csv(OUT/'secondary_surrogate_safe_sensory.csv',index=False)
    selection=pd.DataFrame(selections)
    selection.to_csv(OUT/'secondary_surrogate_safe_audit.csv',index=False)
    fig,axs=plt.subplots(1,2,figsize=(10,4))
    x=np.arange(len(selection))
    axs[0].bar(x-.18,selection.main_stale_hops-selection.source_stale_hops,.36,label='Main chemical projection',color='#d58600')
    axs[0].bar(x+.18,selection.secondary_stale_delta,.36,label='Secondary surrogate screen',color='#367ba5')
    axs[0].axhline(0,color='black',lw=.8);axs[0].set_xticks(x);axs[0].set_xticklabels(selection.source_beer,rotation=45)
    axs[0].set(xlabel='Source Beer integer ID',ylabel='Predicted stale_hops change',title='Proxy constraint only, not measured sensory safety')
    axs[0].legend(frameon=False,fontsize=8)
    axs[1].bar(x,selection.alpha,color='#367ba5');axs[1].set_xticks(x);axs[1].set_xticklabels(selection.source_beer,rotation=45)
    axs[1].set(xlabel='Source Beer integer ID',ylabel='Selected interpolation strength',ylim=(0,1.05),title='Zero means original-spectrum fallback')
    fig.tight_layout();save(fig,'secondary_surrogate_screen')
    print('SECONDARY',selection.to_string(index=False))
    info={'interface':'q1_interface.predict_profiles','n_generated':len(g),'n_transferred':len(t),
          'sensory_dimensions':len(gp.columns),'scale':'50 centered/standardized attachment-4 target dimensions, not raw 0–6',
          'validation_status':'Q1 predictor is separately cross-validated; Q3 images are model projections, not independent sensory measurements.',
          'stale_hops_policy':'No measured chemical/threshold mapping exists. Predicted stale_hops deltas are diagnostic only, not a chemical guarantee.'}
    (OUT/'sensory_interface_metadata.json').write_text(json.dumps(info,ensure_ascii=False,indent=2))
    print(changes[changes.dimension.isin(['X4vg','diacetyl','dms','stale_hops','t2n'])].to_string(index=False))


if __name__=='__main__':main()
