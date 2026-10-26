# AI-assisted development: DeepSeek Harness 0.2.1-rc.2; software attribution: DeepSeek Harness.
# Session routes: gpt-6.1-sol / deepseek-flash; date: 2026-10-23.
# Contributions and verification: paper/AI工具使用详情说明.md; no manual-review claim.
"""Q3 reproducible conditional Gaussian generation; Python 3.9; seed 20261023.
Run: /usr/bin/python3 赛道A-啤酒/code/q3_model.py
All transformations, scalers and support bounds are fit on generator training data only.
"""
from pathlib import Path
import json
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from scipy.spatial.distance import cdist, pdist
from scipy.optimize import minimize
from sklearn.covariance import LedoitWolf
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import StratifiedKFold
from sklearn.metrics import accuracy_score, balanced_accuracy_score
from sklearn.decomposition import PCA

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / '题目/初赛赛题/赛道A/附件'
OUT = ROOT / '赛道A-啤酒/output/q3'
SEED = 20261023
TARGETS = ['Tripel', 'Kriek', 'Lambic']
CORE = ['DMS', 'X2.3.butanedione', 'X4VG', 'X.E..2.nonenal']
# All measured off-flavour annotated chemicals, plus explicit task's 4VG/nonenal.
DEFECTS = CORE + ['acetaldehyde', 'DES', 'H2S', 'MeSH', 'SO2.mg.L.']
plt.rcParams.update({'font.family': 'DejaVu Sans', 'font.size': 10,
                     'axes.spines.top': False, 'axes.spines.right': False,
                     'pdf.fonttype': 42, 'svg.fonttype': 'none'})


def audit(d, cal, meta):
    rows = []
    for f in d.columns[3:]:
        m = meta[meta.field_name_R == f]
        r = {'feature': f, 'unit': m.unit.iloc[0] if len(m) else None,
             'threshold_mean': m.threshold_mean.iloc[0] if len(m) else None,
             'threshold_median': m.threshold_median.iloc[0] if len(m) else None,
             'calibrated': f in cal.columns, 'storage_transform': 'unknown_native',
             'missing_n': int(d[f].isna().sum())}
        if f in cal:
            b = cal.set_index('beer')[f].reindex(d.beer).to_numpy(float)
            a = d[f].to_numpy(float)
            ok = np.isfinite(a) & np.isfinite(b) & (b > 0)
            errors = [np.median(np.abs(a[ok] - g(b[ok]))) for g in
                      [lambda x: x, np.log10, np.log]]
            r.update({'calibration_pairs_positive': int(ok.sum()),
                      'identity_MAE_median': errors[0], 'log10_MAE_median': errors[1],
                      'ln_MAE_median': errors[2],
                      'storage_transform': ['identity', 'log10', 'ln'][np.argmin(errors)],
                      'zero_calibration_n': int(np.sum(b == 0)),
                      'calibration_disagreement_n': int(np.sum(np.abs(a[ok]-[lambda x:x, np.log10, np.log][np.argmin(errors)](b[ok]))>1e-6)),
                      'calibration_max_abs_error': float(np.max(np.abs(a[ok]-[lambda x:x, np.log10, np.log][np.argmin(errors)](b[ok]))))})
            if errors[np.argmin(errors)] > 1e-6:
                raise ValueError('Unresolved transform for ' + f)
        rows.append(r)
    tab = pd.DataFrame(rows)
    tab.to_csv(OUT / 'scale_threshold_audit.csv', index=False)
    return tab


class ConditionalGaussian:
    def __init__(self, audit_table, kappa=2.0, covariance='shared'):
        self.audit_table = audit_table
        self.kappa = kappa
        self.covariance = covariance

    def native_to_work(self, x):
        v = np.asarray(x, dtype=float).copy()
        v = np.where(np.isfinite(v), v, self.median)
        v[:, self.raw] = np.log1p(np.maximum(v[:, self.raw], 0) / self.raw_scale)
        return v

    def fit(self, x, labels):
        self.columns = list(x.columns)
        self.median = np.nanmedian(x.to_numpy(float), axis=0)
        self.raw = np.array([self.audit_table.set_index('feature').loc[f, 'storage_transform'] == 'identity'
                             for f in self.columns])
        # Positive median stabilises calibrated raw concentrations without arbitrary units.
        r = x.to_numpy(float)[:, self.raw]
        self.raw_scale = np.array([np.nanmedian(v[v > 0]) if np.any(v > 0) else 1.
                                   for v in r.T])
        w = self.native_to_work(x)
        self.center = w.mean(axis=0)
        self.scale = w.std(axis=0, ddof=1)
        self.scale = np.where(self.scale > 1e-8, self.scale, 1.)
        z = (w - self.center) / self.scale
        self.low = z.min(axis=0)
        self.high = z.max(axis=0)
        self.classes = np.unique(labels)
        self.means, self.n = {}, {}
        residuals = z.copy()
        for s in self.classes:
            idx = np.asarray(labels) == s
            self.n[s] = int(idx.sum())
            empirical = z[idx].mean(axis=0)
            self.means[s] = idx.sum() / (idx.sum() + self.kappa) * empirical
            residuals[idx] -= empirical
        cov = LedoitWolf().fit(residuals).covariance_
        if self.covariance == 'diagonal':
            cov = np.diag(np.diag(cov))
        self.cov = cov + np.eye(z.shape[1]) * 1e-6
        self.chol = np.linalg.cholesky(self.cov)
        self.ztrain = z
        self.labels = np.asarray(labels)
        return self

    def transform(self, x):
        return (self.native_to_work(x) - self.center) / self.scale

    def inverse(self, z):
        v = np.asarray(z) * self.scale + self.center
        v[:, self.raw] = np.expm1(v[:, self.raw]) * self.raw_scale
        return pd.DataFrame(v, columns=self.columns)

    def sample(self, style, n, rng, temperature=0.65):
        z = self.means[style] + temperature * rng.normal(size=(n, len(self.columns))).dot(self.chol.T)
        clipped = ((z < self.low) | (z > self.high)).mean()
        return self.inverse(np.clip(z, self.low, self.high)), float(clipped)

    def constrained_shift(self, x, source='Pils/Lager', target='Tripel', alpha=1.):
        z = self.transform(x)
        uncon = z + alpha * (self.means[target] - self.means[source])
        # Exact convex QP over nine constrained coordinates, then Gaussian conditional adjustment.
        ix = np.array([self.columns.index(f) for f in DEFECTS])
        subcov = self.cov[np.ix_(ix, ix)]
        precision = np.linalg.inv(subcov)
        results = []
        # Missing baseline is NOT imputed to a potentially harmful median cap.
        # For calibrated nonnegative raw defects set the output to zero instead.
        capframe = x.copy()
        for f in DEFECTS:
            if capframe[f].isna().any():
                j = self.columns.index(f)
                if not self.raw[j]:
                    raise ValueError('Cannot certify missing non-raw defect: '+f)
                capframe[f] = capframe[f].fillna(0.)
        caps = self.transform(capframe)[:, ix]
        for row, u, cap in zip(z, uncon, caps):
            objective = lambda a: .5 * (a-u[ix]).dot(precision).dot(a-u[ix])
            gradient = lambda a: precision.dot(a-u[ix])
            opt = minimize(objective, np.minimum(u[ix], cap), jac=gradient,
                           bounds=[(None, b) for b in cap], method='L-BFGS-B',
                           options={'ftol': 1e-12, 'gtol': 1e-9, 'maxiter': 1000})
            if not opt.success and np.max(opt.x-cap) > 1e-8:
                raise RuntimeError(opt.message)
            v = u + self.cov[:, ix].dot(precision).dot(opt.x-u[ix])
            # Intersection with training support is conservative repair, not the QP optimum.
            v = np.clip(v, self.low, self.high)
            v[ix] = np.minimum(v[ix], cap)
            results.append(v)
        return self.inverse(np.array(results)), self.inverse(np.clip(uncon, self.low, self.high))


def energy(a, b):
    # Biased empirical energy distance, non-negative, no asymptotic p-value asserted.
    return float(2*cdist(a, b).mean()-cdist(a, a).mean()-cdist(b, b).mean())


def evaluate(d, features, tab):
    labels = d.tasting_category_fine.to_numpy()
    records, perstyle, predrows = [], [], []
    configs = [('main', 2., 'shared', .65), ('no_mean_shrink', 0., 'shared', .65),
               ('strong_shrink', 10., 'shared', .65), ('diagonal', 2., 'diagonal', .65),
               ('low_temperature', 2., 'shared', .35), ('full_temperature', 2., 'shared', 1.)]
    # Three genuinely disjoint partitions: generator A, recogniser B, held-out real C.
    for repeat in range(3):
        folds = list(StratifiedKFold(3, shuffle=True, random_state=SEED+repeat).split(d, labels))
        groups = [te for tr, te in folds]
        for rot in range(3):
            A, B, C = groups[rot], groups[(rot+1)%3], groups[(rot+2)%3]
            split = repeat*3+rot
            membership=[]
            for role, indices in [('A_generator',A),('B_recognizer',B),('C_real_holdout',C)]:
                for idx in indices:
                    membership.append(dict(split=split,repeat=repeat,rotation=rot,role=role,
                                           beer=int(d.iloc[idx].beer),style=labels[idx]))
            pd.DataFrame(membership).to_csv(OUT/('split_membership_%d.csv'%split),index=False)
            evaluator_model = ConditionalGaussian(tab).fit(d.iloc[B][features], labels[B])
            zb = evaluator_model.transform(d.iloc[B][features])
            zc = evaluator_model.transform(d.iloc[C][features])
            clf = LogisticRegression(C=0.03, class_weight='balanced', max_iter=2000,
                                     random_state=SEED).fit(zb, labels[B])
            realpred = clf.predict(zc)
            for j, idx in enumerate(C):
                predrows.append({'split': split, 'beer': int(d.iloc[idx].beer),
                                 'true_style': labels[idx], 'prediction': realpred[j]})
            for name, kappa, cov, temp in configs:
                m = ConditionalGaussian(tab, kappa, cov).fit(d.iloc[A][features], labels[A])
                rng = np.random.RandomState(SEED+split)
                metricrows = []
                for s in m.classes:
                    g, clipped = m.sample(s, 40, rng, temp)
                    zg = evaluator_model.transform(g)
                    hold = zc[labels[C] == s]
                    # Recogniser never sees generator A or generated samples during fitting.
                    recognized = np.mean(clf.predict(zg) == s)
                    diversity = pdist(zg).mean()/np.sqrt(len(features))
                    realdiv = pdist(hold).mean()/np.sqrt(len(features)) if len(hold)>1 else np.nan
                    nearest = cdist(zg, evaluator_model.transform(d.iloc[A][features])).min(axis=1)
                    ed = energy(zg/np.sqrt(len(features)), hold/np.sqrt(len(features)))
                    # Compare independent real C to generator A, not train-set accuracy.
                    atrain = evaluator_model.transform(d.iloc[A][features])[labels[A] == s]
                    baseline_ed = energy(atrain/np.sqrt(len(features)), hold/np.sqrt(len(features)))
                    refdist = cdist(hold, atrain).min(axis=1)
                    gen_dist = cdist(hold, zg).min(axis=1)
                    r = dict(split=split, config=name, style=s,
                             n_generator=int(sum(labels[A]==s)), n_evaluator=int(sum(labels[B]==s)),
                             n_real_holdout=len(hold), generated_recognition=recognized,
                             real_holdout_recognition=float(np.mean(realpred[labels[C]==s] == s)),
                             energy_distance=ed, empirical_baseline_energy=baseline_ed,
                             diversity=diversity, real_diversity=realdiv,
                             diversity_ratio=diversity/realdiv if realdiv > 0 else np.nan,
                             holdout_to_generated_distance=float(gen_dist.mean()/np.sqrt(len(features))),
                             coverage_vs_training=float(np.mean(gen_dist<=refdist)),
                             nearest_training_distance=float(nearest.mean()/np.sqrt(len(features))),
                             exact_copy_rate=float(np.mean(nearest<1e-8)), clipped_coordinate_rate=clipped)
                    perstyle.append(r)
                    metricrows.append(r)
                zsrc = d.iloc[C][d.iloc[C].tasting_category_fine == 'Pils/Lager'][features]
                trans, uncon = m.constrained_shift(zsrc)
                zs = m.transform(zsrc)
                zt, zu = m.transform(trans), m.transform(uncon)
                mt = m.means['Tripel']
                coreidx = [features.index(f) for f in DEFECTS]
                valid = np.all(zt[:, coreidx] <= zs[:, coreidx]+1e-8, axis=1)
                unvalid = np.all(zu[:, coreidx] <= zs[:, coreidx]+1e-8, axis=1)
                ezs=evaluator_model.transform(zsrc)
                ezt=evaluator_model.transform(trans)
                ezu=evaluator_model.transform(uncon)
                tripel_index=list(clf.classes_).index('Tripel')
                residual_real=np.vstack([zc[labels[C]==s]-zc[labels[C]==s].mean(axis=0) for s in m.classes])
                gc=[]
                for s in m.classes:
                    gg,_=m.sample(s,40,rng,temp)
                    zz=evaluator_model.transform(gg)
                    gc.append(zz-zz.mean(axis=0))
                corr_real=np.corrcoef(residual_real,rowvar=False)
                corr_gen=np.corrcoef(np.vstack(gc),rowvar=False)
                offdiag=np.triu(np.ones(corr_real.shape,dtype=bool),1)
                correlation_mae=float(np.nanmean(np.abs(corr_real[offdiag]-corr_gen[offdiag])))
                complete=zsrc[DEFECTS].notna().all(axis=1).to_numpy()
                observed=zsrc[DEFECTS].notna().to_numpy()
                observedpass=(trans[DEFECTS].to_numpy()<=zsrc[DEFECTS].to_numpy()+1e-9)
                records.append(dict(split=split, config=name,
                    source_tripel_rate=float(np.mean(clf.predict(ezs)=='Tripel')),
                    transfer_tripel_rate=float(np.mean(clf.predict(ezt)=='Tripel')),
                    unconstrained_tripel_rate=float(np.mean(clf.predict(ezu)=='Tripel')),
                    source_tripel_probability=float(clf.predict_proba(ezs)[:,tripel_index].mean()),
                    transfer_tripel_probability=float(clf.predict_proba(ezt)[:,tripel_index].mean()),
                    unconstrained_tripel_probability=float(clf.predict_proba(ezu)[:,tripel_index].mean()),
                    heldout_correlation_MAE=correlation_mae,
                    observed_pair_feasibility=float(observedpass[observed].mean()),
                    complete_case_feasibility=float(valid[complete].mean()) if complete.any() else np.nan,
                    all_defects_verifiable_fraction=float(complete.mean()),
                    missing_source_pair_n=int((~observed).sum()),
                    real_accuracy=accuracy_score(labels[C], realpred),
                    real_balanced_accuracy=balanced_accuracy_score(labels[C], realpred),
                    generated_recognition=np.mean([r['generated_recognition'] for r in metricrows]),
                    energy_distance=np.mean([r['energy_distance'] for r in metricrows]),
                    empirical_baseline_energy=np.mean([r['empirical_baseline_energy'] for r in metricrows]),
                    diversity=np.mean([r['diversity'] for r in metricrows]),
                    diversity_ratio=np.nanmean([r['diversity_ratio'] for r in metricrows]),
                    holdout_coverage=np.mean([r['coverage_vs_training'] for r in metricrows]),
                    clipping=np.mean([r['clipped_coordinate_rate'] for r in metricrows]),
                    imputed_reference_feasibility=valid.mean(), unconstrained_imputed_reference_feasibility=unvalid.mean(),
                    source_target_distance=float(np.linalg.norm(zs-mt,axis=1).mean()/np.sqrt(len(features))),
                    transfer_target_distance=float(np.linalg.norm(zt-mt,axis=1).mean()/np.sqrt(len(features))),
                    unconstrained_target_distance=float(np.linalg.norm(zu-mt,axis=1).mean()/np.sqrt(len(features)))))
            print('Finished split', split, flush=True)
    records = pd.DataFrame(records)
    perstyle = pd.DataFrame(perstyle)
    records.to_csv(OUT/'evaluation_splits.csv', index=False)
    perstyle.to_csv(OUT/'evaluation_by_style.csv', index=False)
    pd.DataFrame(predrows).to_csv(OUT/'real_holdout_predictions.csv', index=False)
    records.groupby('config').agg(['mean','std']).to_csv(OUT/'ablation_summary.csv')
    return records, perstyle


def figures(m, generated, d, features, records, perstyle, physical):
    pca = PCA(2).fit(m.ztrain)
    fig, ax = plt.subplots(figsize=(7.2,5.2))
    colors = dict(Tripel='#d58600', Kriek='#c94863', Lambic='#367ba5')
    for s in TARGETS:
        real = pca.transform(m.ztrain[d.tasting_category_fine == s])
        fake = pca.transform(m.transform(generated[generated.target_style == s][features]))
        ax.scatter(fake[:,0],fake[:,1],s=12,alpha=.22,color=colors[s])
        ax.scatter(real[:,0],real[:,1],s=45,edgecolor='black',lw=.5,color=colors[s],label=s+' real')
    ax.set(xlabel='PC1 (%.1f%%)'%(100*pca.explained_variance_ratio_[0]),
           ylabel='PC2 (%.1f%%)'%(100*pca.explained_variance_ratio_[1]),
           title='Style-conditioned chemical fingerprints (full-data descriptive PCA)')
    ax.legend(frameon=False);fig.tight_layout();save(fig,'chemical_pca')
    summ=records.groupby('config').mean(numeric_only=True)
    fig,axs=plt.subplots(1,3,figsize=(12,4.2))
    for ax,col,title in zip(axs,['generated_recognition','energy_distance','diversity_ratio'],
                            ['Disjoint recogniser target rate','Held-out energy distance (lower better)','Generated / real diversity']):
        vals=summ[col];ax.barh(vals.index,vals.values,color='#367ba5');ax.set_title(title,fontsize=10)
        if col=='diversity_ratio':ax.axvline(1,color='black',ls='--',lw=1)
    fig.tight_layout();save(fig,'heldout_ablation')
    sub=perstyle[(perstyle.config=='main') & perstyle['style'].isin(TARGETS)]
    ag=sub.groupby('style')[['generated_recognition','real_holdout_recognition']].mean().reindex(TARGETS)
    fig,ax=plt.subplots(figsize=(6,4));ag.plot.bar(ax=ax,color=['#367ba5','#d58600'],rot=0)
    ax.set(ylabel='Target recognition rate',ylim=(0,1),title='Disjoint generator / evaluator / held-out real partitions')
    ax.legend(['Generated','Real held out'],frameon=False);fig.tight_layout();save(fig,'target_recognition')
    fig,axs=plt.subplots(2,2,figsize=(9,6))
    labels=['DMS (ug/L)','Diacetyl (mg/L)','4VG (mg/L)','trans-2-nonenal (mg/L)']
    for ax,f,label in zip(axs.flat,CORE,labels):
        ss=physical[physical.feature==f].sort_values('beer')
        ax.plot(ss.beer,ss.source,'o-',label='Pils/Lager source',color='#d58600')
        ax.plot(ss.beer,ss.transferred,'x--',label='Constrained Tripel',color='#367ba5')
        if ss.threshold_median.notna().any(): ax.axhline(ss.threshold_median.iloc[0],color='gray',ls=':',label='Median threshold')
        ax.set(xlabel='Beer ID (integer sample key)',ylabel=label)
    axs[0,0].legend(frameon=False,fontsize=8);fig.tight_layout();save(fig,'defect_constraints')


def save(fig,name):
    for ext in ['png','pdf','svg']:fig.savefig(OUT/(name+'.'+ext),dpi=300,bbox_inches='tight')
    plt.close(fig)


def physical_table(frame, tab):
    v=frame.copy()
    for f in frame.columns:
        row=tab.set_index('feature').loc[f]
        if row.storage_transform=='log10':v[f]=10**v[f]
    return v


def main():
    OUT.mkdir(parents=True,exist_ok=True)
    d=pd.read_csv(DATA/'1.csv')
    cal=pd.read_excel(DATA/'8.xlsx',sheet_name='Calibrated chemical dataset')
    meta=pd.read_excel(DATA/'8.xlsx',sheet_name='Sensory thresholds')
    features=list(d.columns[3:]);tab=audit(d,cal,meta)
    d.groupby('tasting_category_fine').size().rename('n').to_csv(OUT/'style_counts.csv')
    records,perstyle=evaluate(d,features,tab)
    m=ConditionalGaussian(tab).fit(d[features],d.tasting_category_fine)
    rng=np.random.RandomState(SEED);parts=[]
    for s in TARGETS:
        g,rate=m.sample(s,200,rng);g.insert(0,'target_style',s)
        g.insert(0,'sample_id',[s+'_%03d'%i for i in range(200)])
        parts.append(g)
    generated=pd.concat(parts,ignore_index=True)
    generated.to_csv(OUT/'generated_profiles.csv',index=False)
    calibrated_features=tab[tab.calibrated].feature.tolist()
    genphysical=physical_table(generated[calibrated_features],tab)
    pd.concat([generated[['sample_id','target_style']],genphysical],axis=1).to_csv(OUT/'generated_calibrated_units.csv',index=False)
    src=d[d.tasting_category_fine=='Pils/Lager'].copy()
    transfer,uncon=m.constrained_shift(src[features]);transfer.insert(0,'source_beer',src.beer.to_numpy())
    transfer.insert(0,'target_style','Tripel');transfer.insert(0,'sample_id',['transfer_%s'%i for i in src.beer])
    transfer.to_csv(OUT/'transferred_profiles.csv',index=False)
    uncon.insert(0,'source_beer',src.beer.to_numpy());uncon.to_csv(OUT/'unconstrained_transfers.csv',index=False)
    phys=physical_table(transfer[calibrated_features],tab)
    pd.concat([transfer[['sample_id','target_style','source_beer']],phys],axis=1).to_csv(OUT/'transferred_calibrated_units.csv',index=False)
    sourcephys=physical_table(src[calibrated_features].reset_index(drop=True),tab)
    rows=[]
    for i,beer in enumerate(src.beer):
        for f in DEFECTS:
            md=tab.set_index('feature').loc[f]
            a=sourcephys.loc[i,f];b=phys.loc[i,f]
            rows.append(dict(beer=int(beer),feature=f,unit=md.unit,source=a,transferred=b,
                             delta=b-a,threshold_mean=md.threshold_mean,threshold_median=md.threshold_median,
                             source_observed=bool(pd.notna(a)),
                             missing_source_policy='none' if pd.notna(a) else 'output_zero_nonnegative_assumption',
                             source_excess_median=max(a-md.threshold_median,0) if pd.notna(md.threshold_median) and pd.notna(a) else np.nan,
                             transfer_excess_median=max(b-md.threshold_median,0) if pd.notna(md.threshold_median) else np.nan,
                             concentration_nonworsening=bool(b<=a+1e-9) if pd.notna(a) else np.nan))
    physical=pd.DataFrame(rows);physical.to_csv(OUT/'transfer_defect_audit.csv',index=False)
    zs=m.transform(src[features]);zt=m.transform(transfer[features]);zu=m.transform(uncon[features]);mu=m.means['Tripel'];p=len(features)
    distances=pd.DataFrame({'source_beer':src.beer.to_numpy(),'source_distance':np.linalg.norm(zs-mu,axis=1)/np.sqrt(p),
                            'constrained_distance':np.linalg.norm(zt-mu,axis=1)/np.sqrt(p),
                            'unconstrained_distance':np.linalg.norm(zu-mu,axis=1)/np.sqrt(p)})
    distances.to_csv(OUT/'transfer_distances.csv',index=False)
    sens=[]
    for alpha in [.25,.5,.75,1.,1.25]:
        tt,uu=m.constrained_shift(src[features],alpha=alpha);zz=m.transform(tt)
        observed=src[DEFECTS].notna().to_numpy()
        passed=tt[DEFECTS].to_numpy()<=src[DEFECTS].to_numpy()+1e-9
        sens.append(dict(alpha=alpha,mean_target_distance=np.linalg.norm(zz-mu,axis=1).mean()/np.sqrt(p),
                         mean_source_displacement=np.linalg.norm(zz-zs,axis=1).mean()/np.sqrt(p),
                         observed_pair_feasibility=float(passed[observed].mean()),
                         all_defects_verifiable_fraction=float(observed.all(axis=1).mean())))
    pd.DataFrame(sens).to_csv(OUT/'transfer_strength_sensitivity.csv',index=False)
    thresholds=[]
    for convention in ['threshold_mean','threshold_median']:
        for factor in [.5,1.,2.]:
            known=physical[physical[convention].notna() & physical.source_observed].copy();th=known[convention]*factor
            thresholds.append(dict(convention=convention,factor=factor,observed_pairs=len(known),
                 source_exceedances=int((known.source>th).sum()),transfer_exceedances=int((known.transferred>th).sum()),
                 excess_nonworsening_rate=float(np.mean(np.maximum(known.transferred-th,0)<=np.maximum(known.source-th,0)+1e-9))))
    pd.DataFrame(thresholds).to_csv(OUT/'threshold_sensitivity.csv',index=False)
    # Save transparent model arrays; not used to assert independent validity.
    np.savez_compressed(OUT/'conditional_gaussian_parameters.npz',columns=features,center=m.center,scale=m.scale,
                        covariance=m.cov,means=np.array([m.means[s] for s in m.classes]),classes=m.classes,
                        low=m.low,high=m.high,median=m.median,raw=m.raw,raw_scale=m.raw_scale)
    figures(m,generated,d,features,records,perstyle,physical)
    info={'seed':SEED,'n_samples':len(d),'n_features':p,'generated_per_target':200,
          'style_counts':d.tasting_category_fine.value_counts().to_dict(),
          'full_transfer_source_distance':distances.source_distance.mean(),
          'full_transfer_target_distance':distances.constrained_distance.mean(),
          'full_transfer_distance_reduction_fraction':1-distances.constrained_distance.mean()/distances.source_distance.mean(),
          'observed_pair_feasibility':float(physical.loc[physical.source_observed,'concentration_nonworsening'].astype(bool).mean()),
          'observed_pair_n':int(physical.source_observed.sum()),
          'unknown_pair_n':int((~physical.source_observed).sum()),
          'all_defects_verifiable_fraction':float(physical.groupby('beer').source_observed.all().mean()),
          'fully_observed_verified_sample_n':int(physical.groupby('beer').source_observed.all().sum()),
          'unidentifiable_constraints':['Stale hops: sensory attribute, no specific chemical threshold','trans-2-nonenal threshold absent; direct concentration nonincrease used'],
          'validation_design':'3 repeats x 3 rotations; generator/evaluator/real holdout mutually disjoint; all preprocessing fold-local; configs prespecified, no best-model selection on holdout',
          'model_kappa':2.,'temperature':.65}
    (OUT/'run_metadata.json').write_text(json.dumps(info,indent=2,ensure_ascii=False))
    print(json.dumps(info,ensure_ascii=False,indent=2))
    from q3_sensory import main as sensory_main
    from q3_verify import main as verify_main
    sensory_main()
    verify_main()


if __name__=='__main__':main()
